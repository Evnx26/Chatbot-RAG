"""End-to-end RAG eval against a running stack. Run from backend/:

    uv run python evals/run_eval.py                 # needs docker compose up + a real NVIDIA key
    uv run python evals/run_eval.py --write         # also writes docs/eval-results.md

It logs in as the demo Admin, replaces the Toko Demo FAQ Knowledge, asks every question
in toko_demo_questions.json through POST /conversations/messages, and reports two metrics TOGETHER:

- accuracy on answerable questions (keyword alternatives, so paraphrases still pass)
- refusal rate on trap questions (near-topic questions the FAQ does NOT answer)

Reporting both matters: a bot that always says "I don't know" would score 100% on traps
but 0% on accuracy. Accuracy, false refusals, and trap refusals must all look good.
"""

import argparse
import json
import os
import re
import statistics
import sys
import time
from datetime import date
from pathlib import Path

import httpx
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FAQ_FILENAME = "toko_demo_faq.md"
env = {**dotenv_values(ROOT / ".env"), **os.environ}


def normalise(text: str) -> str:
    """Lowercase, unify dashes and whitespace so '2–4' and '2 - 4' compare alike."""
    return re.sub(r"\s+", " ", text.lower().replace("–", "-").replace("—", "-")).strip()


def is_correct(answer: str, expect: list[list[str]]) -> bool:
    haystack = normalise(answer)
    return all(any(normalise(alt) in haystack for alt in group) for group in expect)


def parse_sse(lines) -> list[tuple[str, dict]]:
    events, name = [], None
    for line in lines:
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: ") and name:
            events.append((name, json.loads(line.removeprefix("data: "))))
    return events


def login(client: httpx.Client) -> dict:
    res = client.post(
        "/auth/login",
        json={"email": env["SEED_DEMO_ADMIN_EMAIL"], "password": env["SEED_DEMO_ADMIN_PASSWORD"]},
    )
    res.raise_for_status()
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def replace_faq(client: httpx.Client, headers: dict) -> int:
    for item in client.get("/knowledge", headers=headers).json():
        if item["filename"] == FAQ_FILENAME:
            client.delete(f"/knowledge/{item['id']}", headers=headers).raise_for_status()
    res = client.post(
        "/knowledge",
        files={"file": (FAQ_FILENAME, (HERE / FAQ_FILENAME).read_bytes(), "text/markdown")},
        headers=headers,
    )
    res.raise_for_status()
    return res.json()["chunk_count"]


def ask(client: httpx.Client, headers: dict, question: str) -> dict:
    started = time.time()
    first_token = None
    with client.stream("POST", "/conversations/messages", json={"message": question}, headers=headers) as res:
        res.raise_for_status()
        events = []
        for event in parse_sse(res.iter_lines()):
            if event[0] == "token" and first_token is None:
                first_token = time.time() - started
            events.append(event)
    names = [n for n, _ in events]
    if "error" in names:
        raise RuntimeError(f"chat returned an error event: {events[-1][1]}")
    return {
        "answer": "".join(d["text"] for n, d in events if n == "token").strip(),
        "answered": events[-1][1]["answered"],
        "first_token_s": first_token or 0.0,
        "total_s": time.time() - started,
    }


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--delay", type=float, default=1.5, help="seconds between questions (free-tier rate limits)")
    parser.add_argument("--write", action="store_true", help="write docs/eval-results.md")
    args = parser.parse_args()

    questions = json.loads((HERE / "toko_demo_questions.json").read_text(encoding="utf-8"))
    with httpx.Client(base_url=args.base_url, timeout=120) as client:
        headers = login(client)
        chunks = replace_faq(client, headers)
        print(f"FAQ uploaded ({chunks} chunks). Asking {len(questions)} questions...\n")

        rows = []
        for q in questions:
            result = ask(client, headers, q["question"])
            correct = is_correct(result["answer"], q["expect"]) if q["kind"] == "answerable" else None
            rows.append({**q, **result, "correct": correct})
            mark = {"answerable": "✓" if correct and result["answered"] else "✗", "trap": "✓" if not result["answered"] else "✗"}[q["kind"]]
            print(f"{mark} {q['id']} answered={result['answered']!s:5} {q['question']}")
            time.sleep(args.delay)

        logged = {u["question"] for u in client.get("/unanswered-questions", headers=headers).json()}

    answerable = [r for r in rows if r["kind"] == "answerable"]
    traps = [r for r in rows if r["kind"] == "trap"]
    accuracy = sum(1 for r in answerable if r["answered"] and r["correct"]) / len(answerable)
    false_refusal = sum(1 for r in answerable if not r["answered"]) / len(answerable)
    trap_refusal = sum(1 for r in traps if not r["answered"]) / len(traps)
    trap_logged = sum(1 for r in traps if r["question"] in logged) / len(traps)
    first_token = statistics.median(r["first_token_s"] for r in rows)
    total = statistics.median(r["total_s"] for r in rows)

    summary = [
        ("Answerable accuracy", f"{accuracy:.0%}", f"{sum(1 for r in answerable if r['answered'] and r['correct'])}/{len(answerable)}"),
        ("False refusal rate (answerable questions refused)", f"{false_refusal:.0%}", f"{sum(1 for r in answerable if not r['answered'])}/{len(answerable)}"),
        ("Trap refusal rate (did not make things up)", f"{trap_refusal:.0%}", f"{sum(1 for r in traps if not r['answered'])}/{len(traps)}"),
        ("Trap questions logged as Unanswered Question", f"{trap_logged:.0%}", f"{sum(1 for r in traps if r['question'] in logged)}/{len(traps)}"),
        ("Median time to first token", f"{first_token:.1f}s", ""),
        ("Median total time", f"{total:.1f}s", ""),
    ]
    print("\n" + "\n".join(f"{name:55} {value:>6}  {detail}" for name, value, detail in summary))

    if args.write:
        lines = [
            "# Eval results",
            "",
            f"Run on {date.today().isoformat()} against `{env.get('LLM_MODEL')}` (chat) and "
            f"`{env.get('EMBEDDING_MODEL')}` (embedding). Dataset: `backend/evals/toko_demo_questions.json` "
            f"({len(answerable)} answerable, {len(traps)} trap questions), knowledge: `backend/evals/toko_demo_faq.md`.",
            "",
            "| Metric | Result | Count |",
            "|---|---|---|",
            *(f"| {name} | {value} | {detail} |" for name, value, detail in summary),
            "",
            "## Per question",
            "",
            "| ID | Kind | Question | Answered | OK | Answer |",
            "|---|---|---|---|---|---|",
        ]
        for r in rows:
            ok = (r["answered"] and r["correct"]) if r["kind"] == "answerable" else (not r["answered"])
            snippet = r["answer"].replace("|", "/").replace("\n", " ")[:110]
            lines.append(f"| {r['id']} | {r['kind']} | {r['question']} | {r['answered']} | {'✓' if ok else '✗'} | {snippet} |")
        target = ROOT / "docs" / "eval-results.md"
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nWrote {target}")


if __name__ == "__main__":
    main()
