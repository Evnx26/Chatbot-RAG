"""End-to-end RAG eval against a running stack. Run from backend/:

    uv run python evals/run_eval.py --label baseline-1 --write
    uv run python evals/run_eval.py --split holdout --label final --write   # run ONCE, at the end

What it does, every run:
  1. signs up a brand-new Business (random email), so earlier runs and the demo shop can
     never contaminate the numbers; the Business is deleted afterwards (--keep to inspect it)
  2. uploads every file in evals/knowledge/ (the FAQ plus decoy files, several times TOP_K)
  3. asks each question through POST /conversations/messages, threading multi-turn dialogues
  4. recomputes retrieval in-process with the graph's own condense + retrieve nodes, to measure
     recall@k (does a chunk holding the evidence reach the grader?) and distances

Reported together, because each alone can be gamed: accuracy on answerable questions, refusals
of answerable questions, trap refusals, errors, and answers that are really refusals.
Dev questions are for tuning; hold-out questions are run once at the end.
"""

import argparse
import json
import os
import secrets
import statistics
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(HERE))

from scoring import (  # noqa: E402
    evidence_found,
    first_evidence_rank,
    is_correct,
    looks_like_refusal,
    normalise,
    readable_in_english,
)

env = {**dotenv_values(ROOT / ".env"), **os.environ}


def configure_in_process_app() -> None:
    """Point the app modules (used for the in-process retrieval) at the local stack."""
    host = f"localhost:{env.get('DB_HOST_PORT', '5433')}"
    os.environ.setdefault(
        "DATABASE_URL", f"postgresql+psycopg://app_user:{env['APP_DB_PASSWORD']}@{host}/{env['POSTGRES_DB']}"
    )
    for key in ("NVIDIA_API_KEY", "LLM_MODEL", "EMBEDDING_MODEL"):
        os.environ.setdefault(key, env.get(key) or "")
    os.environ.setdefault("EMBEDDING_CACHE_DIR", str(ROOT / ".cache" / "embeddings"))


def owner_engine():
    from sqlalchemy import create_engine

    host = f"localhost:{env.get('DB_HOST_PORT', '5433')}"
    return create_engine(f"postgresql+psycopg://{env['POSTGRES_USER']}:{env['POSTGRES_PASSWORD']}@{host}/{env['POSTGRES_DB']}")


# --- talking to the API ---


def parse_sse(lines) -> list[tuple[str, dict]]:
    events, name = [], None
    for line in lines:
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: ") and name:
            events.append((name, json.loads(line.removeprefix("data: "))))
    return events


def signup_fresh_business(client: httpx.Client) -> tuple[dict, str, tuple[str, str]]:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # example.com: the email validator rejects reserved TLDs such as .test
    credentials = (f"eval-{uuid.uuid4().hex[:10]}@example.com", secrets.token_urlsafe(18))
    res = client.post(
        "/auth/signup",
        json={
            "business_name": f"Eval {stamp}",
            "full_name": "Eval Runner",
            "email": credentials[0],
            "password": credentials[1],
        },
    )
    res.raise_for_status()
    headers = {"Authorization": f"Bearer {res.json()['access_token']}"}
    business_id = client.get("/auth/me", headers=headers).json()["business"]["id"]
    return headers, business_id, credentials


def relogin(client: httpx.Client, headers: dict, credentials: tuple[str, str]) -> None:
    """Access tokens last 60 minutes and a slow run (free-tier rate limits) can outlive one.
    Refresh the token in place so every later request keeps working."""
    res = client.post("/auth/login", json={"email": credentials[0], "password": credentials[1]})
    res.raise_for_status()
    headers["Authorization"] = f"Bearer {res.json()['access_token']}"


def upload_knowledge(client: httpx.Client, headers: dict) -> int:
    chunks = 0
    for path in sorted((HERE / "knowledge").glob("*.md")):
        res = client.post(
            "/knowledge", files={"file": (path.name, path.read_bytes(), "text/markdown")}, headers=headers
        )
        res.raise_for_status()
        chunks += res.json()["chunk_count"]
    return chunks


def upload_catalog(client: httpx.Client, headers: dict) -> int:
    """The demo catalog goes in through the same CSV import the Admin uses."""
    from app.seed import CATALOG_CSV

    res = client.post(
        "/products/import", files={"file": (CATALOG_CSV.name, CATALOG_CSV.read_bytes(), "text/csv")}, headers=headers
    )
    res.raise_for_status()
    return res.json()["created"] + res.json()["updated"]


def send_message(
    client: httpx.Client,
    headers: dict,
    message: str,
    conversation_id: str | None,
    credentials: tuple[str, str] | None = None,
    retried: bool = False,
) -> dict:
    started = time.time()
    first_token = None
    body = {"message": message}
    if conversation_id:
        body["conversation_id"] = conversation_id
    result = {"answer": "", "answered": None, "error": None, "conversation_id": conversation_id, "first_token_s": 0.0}
    try:
        with client.stream("POST", "/conversations/messages", json=body, headers=headers) as res:
            res.raise_for_status()
            events = []
            for event in parse_sse(res.iter_lines()):
                if event[0] == "token" and first_token is None:
                    first_token = time.time() - started
                events.append(event)
    except httpx.HTTPError as exc:
        expired = isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 401
        if expired and credentials and not retried:
            relogin(client, headers, credentials)
            return send_message(client, headers, message, conversation_id, credentials, retried=True)
        result["error"] = f"http: {exc}"
        result["total_s"] = time.time() - started
        return result
    for name, data in events:
        if name == "meta":
            result["conversation_id"] = data["conversation_id"]
        elif name == "error":
            result["error"] = data.get("detail", "error")
    result["answer"] = "".join(d["text"] for n, d in events if n == "token").strip()
    done = [d for n, d in events if n == "done"]
    result["answered"] = done[0]["answered"] if done else None
    result["first_token_s"] = first_token or 0.0
    result["total_s"] = time.time() - started
    return result


# --- in-process retrieval metrics ---

RANK_DEPTH = 10  # how deep to look for the first chunk holding the evidence
ERROR_WARNING_SHARE = 0.05  # above this share of failed requests a run is not comparable


def measure_retrieval(business_id: str, turns: list[str], bot_answers: list[str], gold: list[str] | None) -> dict:
    """Run the graph's own condense + retrieve for the final turn, with the real history."""
    from app.rag.graph import MAX_DISTANCE, TOP_K, condense, retrieve

    history: list[tuple[str, str]] = []
    for visitor_turn, bot_answer in zip(turns[:-1], bot_answers, strict=False):
        history += [("visitor", visitor_turn), ("bot", bot_answer)]
    # Ask the graph's own retrieve node for RANK_DEPTH chunks. The grader only ever sees the
    # first TOP_K, so recall is judged on those; the deeper tail is used for the rank metric.
    state = {"business_id": uuid.UUID(business_id), "question": turns[-1], "history": history, "top_k": RANK_DEPTH}
    state.update(condense(state))
    chunks = retrieve(state)["chunks"]
    seen_by_grader = chunks[:TOP_K]
    measured = {
        "standalone": state["standalone_question"],
        "top1_distance": chunks[0].distance if chunks else None,
    }
    if gold:
        measured["recall"] = evidence_found([c.content for c in seen_by_grader], gold)
        measured["recall_after_filter"] = evidence_found(
            [c.content for c in seen_by_grader if c.distance <= MAX_DISTANCE], gold
        )
        measured["rank"] = first_evidence_rank([c.content for c in chunks], gold)
    return measured


# --- reporting ---


def seconds(value: float | None) -> str:
    return "-" if value is None else f"{value:.1f} detik"


def decimals(value: float | None) -> str:
    return "-" if value is None else f"{value:.3f}"


def pct(part: int, whole: int) -> str:
    return f"{part / whole:.0%}" if whole else "-"


def question_ok(row: dict) -> bool:
    if row["error"]:
        return False
    if row["kind"] in ("answerable", "not_sold"):
        return bool(row["answered"]) and row["correct"]
    return row["answered"] is False


def summarise(rows: list[dict], logged: dict[str, set[str]]) -> dict:
    # The Knowledge metrics are computed on Knowledge questions only, so they stay comparable
    # with every run before the catalog existed. Catalog questions get their own metrics.
    knowledge = [r for r in rows if r["source"] == "knowledge"]
    catalog = [r for r in rows if r["source"] == "catalog"]
    answerable = [r for r in knowledge if r["kind"] == "answerable"]
    traps = [r for r in knowledge if r["kind"] == "trap"]
    catalog_answerable = [r for r in catalog if r["kind"] == "answerable"]
    not_sold = [r for r in catalog if r["kind"] == "not_sold"]
    not_sold_logged = [r for r in not_sold if r["turns"][-1] in logged.get("product_not_found", set())]
    ok_ans = [r for r in answerable if question_ok(r)]
    with_gold = [r for r in answerable if "recall" in r]
    trap_declined = [r for r in traps if r["answered"] is False and not r["error"]]
    trap_logged = [r for r in trap_declined if r["turns"][-1] in logged.get("not_in_knowledge", set())]
    english_declines = [r for r in trap_declined if r["category"] == "trap_english"]
    ttfts = [r["first_token_s"] for r in knowledge if r["first_token_s"]]
    catalog_ttfts = [r["first_token_s"] for r in catalog if r["first_token_s"]]
    totals = [r["total_s"] for r in rows]
    top1_ans = [r["top1_distance"] for r in answerable if r.get("top1_distance") is not None]
    top1_trap = [r["top1_distance"] for r in traps if r.get("top1_distance") is not None]
    return {
        "n_answerable": len(answerable),
        "n_trap": len(traps),
        "accuracy": (len(ok_ans), len(answerable)),
        "false_refusal": (sum(1 for r in answerable if r["answered"] is False and not r["error"]), len(answerable)),
        "wrong_answer": (sum(1 for r in answerable if r["answered"] and not r["correct"]), len(answerable)),
        "refusal_text": (sum(1 for r in knowledge if r["answered"] and looks_like_refusal(r["answer"])), len(knowledge)),
        "catalog_accuracy": (sum(1 for r in catalog_answerable if question_ok(r)), len(catalog_answerable)),
        "catalog_declined": (
            sum(1 for r in catalog_answerable if r["answered"] is False and not r["error"]),
            len(catalog_answerable),
        ),
        "not_sold_ok": (sum(1 for r in not_sold if question_ok(r)), len(not_sold)),
        "not_sold_logged": (len(not_sold_logged), len(not_sold)),
        "catalog_ttft_median": statistics.median(catalog_ttfts) if catalog_ttfts else None,
        "trap_refused": (len(trap_declined), len(traps)),
        "trap_logged": (len(trap_logged), len(traps)),
        # An English Visitor must get an English decline (the persona rule).
        "decline_english": (
            sum(1 for r in english_declines if readable_in_english(r["answer"])),
            len(english_declines),
        ),
        "errors": (sum(1 for r in rows if r["error"]), len(rows)),
        "repeated": (sum(1 for r in rows if r.get("retries")), len(rows)),
        "recall": (sum(1 for r in with_gold if r["recall"]), len(with_gold)),
        "recall_after_filter": (sum(1 for r in with_gold if r["recall_after_filter"]), len(with_gold)),
        "rank1": (sum(1 for r in with_gold if r.get("rank") == 1), len(with_gold)),
        "mrr": statistics.mean((1 / r["rank"]) if r.get("rank") else 0.0 for r in with_gold) if with_gold else None,
        "ttft_median": statistics.median(ttfts) if ttfts else None,
        "total_p90": sorted(totals)[int(0.9 * (len(totals) - 1))] if totals else 0.0,
        "top1_answerable": (min(top1_ans), max(top1_ans)) if top1_ans else None,
        "top1_trap": (min(top1_trap), max(top1_trap)) if top1_trap else None,
    }


def by_category(rows: list[dict]) -> list[tuple[str, int, int]]:
    categories = {}
    for row in rows:
        total, ok = categories.get(row["category"], (0, 0))
        categories[row["category"]] = (total + 1, ok + question_ok(row))
    return [(name, ok, total) for name, (total, ok) in categories.items()]


def write_reports(args, rows, summary, chunks, products, models_used) -> None:
    today = datetime.now().strftime("%Y-%m-%d")
    s = summary
    ratio = lambda key: f"{pct(*s[key])} ({s[key][0]}/{s[key][1]})"  # noqa: E731
    top1 = lambda key: f"{s[key][0]:.2f} sampai {s[key][1]:.2f}" if s[key] else "-"  # noqa: E731
    lines = [
        "# Hasil eval",
        "",
        f"Dijalankan {today}, label `{args.label}`, split `{args.split}`. Model chat `{models_used[0]}`, "
        f"embedding `{models_used[1]}`. Business eval dibuat baru untuk run ini"
        f"{' dan dibiarkan (--keep)' if args.keep else ' dan dihapus sesudahnya'}. "
        f"Knowledge: 5 berkas, {chunks} chunk. Katalog: {products} Product dari `app/seed_data/toko_demo_products.csv`. "
        "Dataset: `backend/evals/toko_demo_questions.json`.",
        "",
        "## Ringkasan",
        "",
        "| Metrik | Hasil |",
        "|---|---|",
        f"| Akurasi pertanyaan yang bisa dijawab | {ratio('accuracy')} |",
        f"| Pertanyaan yang bisa dijawab tapi ditolak | {ratio('false_refusal')} |",
        f"| Dijawab tapi salah | {ratio('wrong_answer')} |",
        f"| Jebakan ditolak (tidak mengarang) | {ratio('trap_refused')} |",
        f"| Jebakan tercatat sebagai Unanswered Question | {ratio('trap_logged')} |",
        f"| Penolakan untuk pertanyaan Inggris terbaca dalam bahasa Inggris | {ratio('decline_english')} |",
        f"| Dijawab (`answered=True`) tapi isinya penolakan (Knowledge) | {ratio('refusal_text')} |",
        f"| Katalog: akurasi pertanyaan Product | {ratio('catalog_accuracy')} |",
        f"| Katalog: pertanyaan Product yang ditolak | {ratio('catalog_declined')} |",
        f"| Katalog: Product tak dijual dijawab dengan benar | {ratio('not_sold_ok')} |",
        f"| Katalog: Product tak dijual tercatat `product_not_found` | {ratio('not_sold_logged')} |",
        f"| Error model (setelah diulang) | {ratio('errors')} |",
        f"| Pertanyaan yang diulang karena error provider | {ratio('repeated')} |",
        f"| Recall@k (chunk berisi bukti sampai ke grader, sebelum filter jarak) | {ratio('recall')} |",
        f"| Recall setelah filter jarak | {ratio('recall_after_filter')} |",
        f"| Bukti di peringkat 1 (kedalaman {RANK_DEPTH}) | {ratio('rank1')} |",
        f"| MRR peringkat bukti pertama (kedalaman {RANK_DEPTH}) | {decimals(s['mrr'])} |",
        f"| Jarak top-1, bisa dijawab | {top1('top1_answerable')} |",
        f"| Jarak top-1, jebakan | {top1('top1_trap')} |",
        f"| Median waktu sampai token pertama (Knowledge) | {seconds(s['ttft_median'])} |",
        f"| Median waktu sampai token pertama (katalog) | {seconds(s['catalog_ttft_median'])} |",
        f"| Persentil 90 waktu total | {s['total_p90']:.1f} detik |",
        "",
        "## Per kategori",
        "",
        "| Kategori | Benar | Total |",
        "|---|---|---|",
        *(f"| {name} | {ok} | {total} |" for name, ok, total in sorted(by_category(rows))),
        "",
        "## Per pertanyaan",
        "",
        "| ID | Kategori | Pertanyaan | Dijawab | OK | Recall | Peringkat | Jarak | Jawaban |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        recall = "-" if "recall" not in r else ("ya" if r["recall"] else "tidak")
        rank = "-" if "recall" not in r else (str(r["rank"]) if r.get("rank") else f">{RANK_DEPTH}")
        distance = "-" if r.get("top1_distance") is None else f"{r['top1_distance']:.2f}"
        shown = "error: " + r["error"] if r["error"] else r["answer"]
        shown = shown.replace("|", "/").replace("\n", " ")[:100]
        question = " / ".join(r["turns"]).replace("|", "/")
        lines.append(
            f"| {r['id']} | {r['category']} | {question} | {r['answered']} | {'ya' if question_ok(r) else 'tidak'} "
            f"| {recall} | {rank} | {distance} | {shown} |"
        )
    (ROOT / "docs" / "eval-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    history = ROOT / "docs" / "eval-history.md"
    if not history.exists():
        history.write_text(
            "# Riwayat eval\n\nSatu baris per run, supaya perubahan skor bisa dikaitkan ke langkah yang menyebabkannya. "
            "Run dev boleh berulang; run hold-out hanya sekali, di akhir.\n\n"
            "| Tanggal | Label | Split | Akurasi | Ditolak (bisa dijawab) | Jebakan ditolak | Tercatat | Recall@k | Error | TTFT median | MRR | Katalog | Tak dijual tercatat |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|\n",
            encoding="utf-8",
        )
    with history.open("a", encoding="utf-8") as f:
        f.write(
            f"| {today} | {args.label} | {args.split} | {ratio('accuracy')} | {ratio('false_refusal')} | "
            f"{ratio('trap_refused')} | {ratio('trap_logged')} | {ratio('recall')} | "
            f"{ratio('errors')}{' ⚠ tercemar' if s['errors'][0] / max(1, s['errors'][1]) > ERROR_WARNING_SHARE else ''} | "
            f"{seconds(s['ttft_median'])} | {decimals(s['mrr'])} | {ratio('catalog_accuracy')} | {ratio('not_sold_logged')} |\n"
        )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--delay", type=float, default=1.5, help="seconds between turns (free-tier rate limits)")
    parser.add_argument("--retries", type=int, default=2, help="times a question is repeated after a provider error")
    parser.add_argument("--retry-wait", type=float, default=30.0, help="base pause in seconds before a repeat (grows per repeat)")
    parser.add_argument("--split", choices=["dev", "holdout", "all"], default="dev")
    parser.add_argument("--label", default="run", help="name of this run in docs/eval-history.md")
    parser.add_argument(
        "--source", choices=["knowledge", "catalog", "all"], default="all",
        help="which half of the dataset to ask; the hold-out of each half is run ONCE, separately",
    )
    parser.add_argument("--only", default="", help="comma-separated question ids (debugging; skews the metrics)")
    parser.add_argument("--keep", action="store_true", help="keep the eval Business instead of deleting it")
    parser.add_argument("--write", action="store_true", help="write docs/eval-results.md and append to docs/eval-history.md")
    args = parser.parse_args()
    if args.split == "holdout" and not args.only:
        print("NOTE: the hold-out split is meant to be run ONCE, at the end of the work.\n")

    configure_in_process_app()
    questions = json.loads((HERE / "toko_demo_questions.json").read_text(encoding="utf-8"))
    wanted = {i.strip() for i in args.only.split(",") if i.strip()}
    questions = [
        q for q in questions
        if (not wanted or q["id"] in wanted)
        and (args.split == "all" or q["split"] == args.split)
        and (args.source == "all" or q["source"] == args.source)
    ]

    rows: list[dict] = []
    business_id = None
    with httpx.Client(base_url=args.base_url, timeout=180) as client:
        headers, business_id, credentials = signup_fresh_business(client)
        try:
            chunks = upload_knowledge(client, headers)
            products = upload_catalog(client, headers)
            print(
                f"Business eval {business_id[:8]} dibuat, {chunks} chunk dan {products} Product diunggah. "
                f"{len(questions)} pertanyaan ({args.split}).\n"
            )
            for q in questions:
                # A provider failure (typically HTTP 429 on the free tier) says nothing about answer
                # quality, so the whole question is asked again, in a fresh conversation, after a
                # growing pause. Every repeat is counted and reported, never hidden.
                retries = 0
                while True:
                    conversation_id, bot_answers, last = None, [], None
                    for turn in q["turns"]:
                        last = send_message(client, headers, turn, conversation_id, credentials)
                        conversation_id = last["conversation_id"]
                        bot_answers.append(last["answer"])
                        time.sleep(args.delay)
                        if last["error"]:
                            break
                    if last["error"] and retries < args.retries:
                        retries += 1
                        time.sleep(args.retry_wait * retries)
                        continue
                    break
                row = {**q, **last, "correct": None, "retries": retries}
                if q["kind"] in ("answerable", "not_sold") and not last["error"]:
                    row["correct"] = is_correct(last["answer"], q["expect"]) and not any(
                        normalise(phrase) in normalise(last["answer"]) for phrase in q.get("forbid", [])
                    )
                if q["source"] == "knowledge":  # retrieval metrics describe the Knowledge path only
                    try:
                        row.update(measure_retrieval(business_id, q["turns"], bot_answers[:-1], q.get("gold")))
                    except Exception as exc:  # retrieval metrics must never abort the run
                        row["retrieval_error"] = str(exc)[:80]
                rows.append(row)
                mark = "✓" if question_ok(row) else "✗"
                recall = "" if "recall" not in row else (" recall=✓" if row["recall"] else " recall=✗")
                flag = f" ERROR({last['error'][:40]})" if last["error"] else ""
                flag += f" (diulang {retries}x)" if retries else ""
                print(f"{mark} {q['id']:4} [{q['category']:23}] answered={row['answered']!s:5}{recall}{flag}  {q['turns'][-1][:60]}")

            relogin(client, headers, credentials)  # the token may have expired during a slow run
            res = client.get("/unanswered-questions", headers=headers)
            res.raise_for_status()
            unanswered = res.json()
        finally:
            if business_id and not args.keep:
                from sqlalchemy import text

                with owner_engine().begin() as conn:
                    conn.execute(text("DELETE FROM business WHERE id = :id"), {"id": business_id})

    logged: dict[str, set[str]] = {}
    for item in unanswered:
        logged.setdefault(item["reason"], set()).add(item["question"])
    summary = summarise(rows, logged)

    def show(label: str, key: str) -> None:
        done, total = summary[key]
        print(f"{label:62} {pct(done, total):>5}  ({done}/{total})")

    print()
    show("Akurasi pertanyaan yang bisa dijawab", "accuracy")
    show("Bisa dijawab tapi ditolak", "false_refusal")
    show("Dijawab tapi salah", "wrong_answer")
    show("Jebakan ditolak", "trap_refused")
    show("Jebakan tercatat sebagai Unanswered Question", "trap_logged")
    show("Penolakan Inggris terbaca dalam bahasa Inggris", "decline_english")
    show("Dijawab tapi isinya penolakan (Knowledge)", "refusal_text")
    show("Katalog: akurasi pertanyaan Product", "catalog_accuracy")
    show("Katalog: pertanyaan Product yang ditolak", "catalog_declined")
    show("Katalog: Product tak dijual dijawab dengan benar", "not_sold_ok")
    show("Katalog: Product tak dijual tercatat product_not_found", "not_sold_logged")
    show("Error model (setelah diulang)", "errors")
    show("Pertanyaan yang diulang karena error provider", "repeated")
    if summary["errors"][0] / max(1, summary["errors"][1]) > ERROR_WARNING_SHARE:
        print(
            "\n⚠ PERINGATAN: banyak request gagal (biasanya 429 dari rate limit free tier). Skor jawaban, "
            "jebakan, dan TTFT run ini tidak bisa dibandingkan dengan run lain; hanya metrik retrieval yang sah."
        )
    show("Recall@k (sebelum filter jarak)", "recall")
    show("Recall setelah filter jarak", "recall_after_filter")
    show("Bukti di peringkat 1", "rank1")
    print(f"{'MRR peringkat bukti pertama (kedalaman ' + str(RANK_DEPTH) + ')':62} {decimals(summary['mrr']):>5}")
    print(f"{'Median waktu sampai token pertama (Knowledge)':62} {seconds(summary['ttft_median']):>9}")
    print(f"{'Median waktu sampai token pertama (katalog)':62} {seconds(summary['catalog_ttft_median']):>9}")
    for name, ok, total in sorted(by_category(rows)):
        print(f"   {name:14} {ok}/{total}")

    if args.write:
        models_used = (os.environ.get("LLM_MODEL", "?"), os.environ.get("EMBEDDING_MODEL", "?"))
        write_reports(args, rows, summary, chunks, products, models_used)
        print("\nDitulis: docs/eval-results.md dan docs/eval-history.md")


if __name__ == "__main__":
    main()
