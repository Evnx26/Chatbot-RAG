import json
import uuid

import pytest
from sqlalchemy import text

from app.ai import models
from app.rag.conversation import ThinkFilter
from app.rag.graph import DECLINE_MESSAGE, DECLINE_PROMPT

from .test_auth_api import auth, signup
from .test_knowledge import FAQ, upload


def parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    for block in body.strip().split("\n\n"):
        event, data = block.split("\n", 1)
        events.append((event.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return events


def ask(client, token, message, conversation_id=None):
    body = {"message": message}
    if conversation_id:
        body["conversation_id"] = conversation_id
    res = client.post("/conversations/messages", json=body, headers=auth(token))
    assert res.status_code == 200, res.text
    return parse_sse(res.text)


def answer_text(events) -> str:
    return "".join(data["text"] for name, data in events if name == "token")


def count(owner_engine, table: str) -> int:
    with owner_engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def unanswered_reasons(owner_engine) -> list[str]:
    with owner_engine.connect() as conn:
        return list(conn.execute(text("SELECT reason FROM unanswered_question ORDER BY created_at")).scalars())


@pytest.fixture
def token(client, fake_models):
    token = signup(client, "Toko Satu", "satu@example.com").json()["access_token"]
    assert upload(client, token).status_code == 201
    return token


def test_answers_from_knowledge_and_streams_tokens(client, owner_engine, token):
    events = ask(client, token, "bagaimana pengembalian barang dalam 7 hari")
    names = [name for name, _ in events]
    assert names[0] == "meta"
    assert names[-1] == "done"
    assert names.count("token") > 1  # streamed piece by piece, not one block
    assert "7 hari" in answer_text(events)
    assert events[-1][1]["answered"] is True
    assert count(owner_engine, "conversation") == 1
    assert count(owner_engine, "message") == 2
    assert count(owner_engine, "unanswered_question") == 0


def test_question_outside_knowledge_is_logged_as_unanswered(client, fake_models, token):
    calls_before = len(fake_models.calls)
    events = ask(client, token, "diskon mahasiswa kampus")
    assert answer_text(events).strip() == DECLINE_MESSAGE
    assert events[-1][1]["answered"] is False
    # Nothing relevant was retrieved, so no LLM call was spent on grading or answering, and a
    # first turn has no history to rewrite against (rewriting every turn was rejected, see
    # graph.py). The only call is the short one that words the decline in the Visitor's language.
    new_calls = fake_models.calls[calls_before:]
    assert len(new_calls) == 1
    assert new_calls[0].startswith(DECLINE_PROMPT[:30])

    logged = client.get("/unanswered-questions", headers=auth(token)).json()
    assert [q["question"] for q in logged] == ["diskon mahasiswa kampus"]
    assert logged[0]["reason"] == "not_in_knowledge"


def test_the_decline_is_worded_by_the_model_in_the_visitors_language(client, fake_models, token):
    fake_models.decline_text = "Sorry, I don't have that information. Shall I connect you with an admin?"
    events = ask(client, token, "Do you give a student discount?")
    assert answer_text(events).strip() == fake_models.decline_text
    assert events[-1][1]["answered"] is False
    # The question the Visitor asked reaches the wording prompt, so the model can match the language.
    assert any("Do you give a student discount?" in call and call.startswith(DECLINE_PROMPT[:30]) for call in fake_models.calls)
    assert len(client.get("/unanswered-questions", headers=auth(token)).json()) == 1


@pytest.mark.parametrize("failure", ["raises", "empty"])
def test_a_failing_decline_wording_falls_back_to_the_static_message_not_an_error(
    client, fake_models, token, failure
):
    if failure == "raises":
        fake_models.fail_on_decline = True
    else:
        fake_models.decline_text = ""
    events = ask(client, token, "diskon mahasiswa kampus")
    assert events[-1][0] == "done"
    assert answer_text(events).strip() == DECLINE_MESSAGE
    # The Visitor's language is unknown when the wording fails, so the fallback says it in both.
    assert "Maaf kak" in DECLINE_MESSAGE and "Sorry, I don't have that information" in DECLINE_MESSAGE
    # Still recorded as a Knowledge gap, not as a provider failure.
    logged = client.get("/unanswered-questions", headers=auth(token)).json()
    assert [q["reason"] for q in logged] == ["not_in_knowledge"]


def test_a_first_turn_is_never_rewritten(client, fake_models, token):
    ask(client, token, "pengembalian barang dalam 7 hari")
    assert not any("Pertanyaan terakhir" in call for call in fake_models.calls)


def test_a_follow_up_is_retrieved_with_its_rewrite_not_its_own_words(client, fake_models, token):
    first = ask(client, token, "diskon mahasiswa kampus")
    # The fake embedding is word-based: the follow-up shares no word with the Knowledge, so
    # only the rewritten, self-contained question can find the "7 hari" chunk.
    fake_models.condense_text = "pengembalian barang dalam 7 hari"
    events = ask(client, token, "kalau yang itu gimana", first[0][1]["conversation_id"])
    assert events[-1][1]["answered"] is True
    assert "7 hari" in answer_text(events)


def test_an_empty_rewrite_falls_back_to_the_follow_up_itself(client, fake_models, token):
    first = ask(client, token, "pengembalian barang")
    fake_models.condense_text = ""
    events = ask(client, token, "pengembalian barang dalam 7 hari", first[0][1]["conversation_id"])
    assert events[-1][1]["answered"] is True


def test_near_topic_question_is_rejected_by_the_grader(client, fake_models, token):
    """Retrieval finds related chunks, but the grader says they do not answer it."""
    fake_models.grade_verdict = "TIDAK"
    events = ask(client, token, "pengembalian barang berapa persen biaya admin")
    assert answer_text(events).strip() == DECLINE_MESSAGE
    assert events[-1][1]["answered"] is False
    assert len(client.get("/unanswered-questions", headers=auth(token)).json()) == 1


def test_follow_up_uses_conversation_history(client, fake_models, owner_engine, token):
    first = ask(client, token, "pengembalian barang berapa hari")
    conversation_id = first[0][1]["conversation_id"]
    second = ask(client, token, "kalau labelnya hilang", conversation_id)

    assert second[0][1]["conversation_id"] == conversation_id
    assert any("Riwayat" in call and "pengembalian barang berapa hari" in call for call in fake_models.calls)
    assert count(owner_engine, "conversation") == 1
    assert count(owner_engine, "message") == 4


def test_unknown_conversation_id_is_404(client, fake_models, token):
    res = client.post(
        "/conversations/messages", json={"message": "halo", "conversation_id": str(uuid.uuid4())}, headers=auth(token)
    )
    assert res.status_code == 404


def test_posting_a_message_validates_input_and_requires_auth(client, fake_models, token):
    assert client.post("/conversations/messages", json={"message": "halo"}).status_code == 401
    assert client.post("/conversations/messages", json={"message": ""}, headers=auth(token)).status_code == 422
    assert client.post("/conversations/messages", json={"message": "x" * 2001}, headers=auth(token)).status_code == 422
    assert client.get("/unanswered-questions").status_code == 401


def test_model_failure_while_answering_sends_error_event(client, fake_models, owner_engine, token):
    fake_models.fail_on_answer = True
    events = ask(client, token, "pengembalian barang dalam 7 hari")
    assert events[-1][0] == "error"
    assert "provider exploded" not in json.dumps(events)
    # The Admin still sees the question, marked as a provider failure (not a Knowledge gap).
    assert unanswered_reasons(owner_engine) == ["model_error"]
    # Only the Visitor's question was stored; there is no half-finished answer.
    assert count(owner_engine, "message") == 1


def test_empty_answer_is_an_error_not_an_answered_reply(client, fake_models, owner_engine, token):
    fake_models.answer_text = ""
    events = ask(client, token, "pengembalian barang dalam 7 hari")
    assert events[-1][0] == "error"
    assert "done" not in [name for name, _ in events]
    assert unanswered_reasons(owner_engine) == ["model_error"]
    assert count(owner_engine, "message") == 1  # only the Visitor's question


@pytest.mark.parametrize("verdict", ["**YA**", "Ya.", "ya, konteks memuatnya", " YA\n"])
def test_grader_verdict_is_parsed_tolerantly(client, fake_models, token, verdict):
    fake_models.grade_verdict = verdict
    assert ask(client, token, "pengembalian barang dalam 7 hari")[-1][1]["answered"] is True


def test_unparseable_grader_verdict_is_an_error_not_a_refusal(client, fake_models, owner_engine, token):
    fake_models.grade_verdict = "Rp350.000"  # the grader answered the question instead of grading
    events = ask(client, token, "pengembalian barang dalam 7 hari")
    assert events[-1][0] == "error"
    assert unanswered_reasons(owner_engine) == ["model_error"]


def test_empty_grader_verdict_is_an_error_not_a_refusal(client, fake_models, owner_engine, token):
    fake_models.grade_verdict = ""
    events = ask(client, token, "pengembalian barang dalam 7 hari")
    assert events[-1][0] == "error"
    assert unanswered_reasons(owner_engine) == ["model_error"]


def test_embedding_failure_sends_error_event(client, fake_models, monkeypatch, token):
    class Broken:
        def embed_query(self, text):
            raise ConnectionError("embedding down")

    monkeypatch.setattr(models, "get_embeddings", lambda: Broken())
    events = ask(client, token, "pengembalian barang")
    assert events[-1][0] == "error"
    assert "embedding down" not in json.dumps(events)


def test_no_db_connection_is_held_open_while_the_answer_streams(client, fake_models, owner_engine, token):
    seen = {}

    def inspect_connections():
        with owner_engine.connect() as conn:
            seen["idle_in_transaction"] = conn.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE usename = 'app_user' AND state LIKE 'idle in transaction%'"
                )
            ).scalar_one()

    fake_models.on_answer = inspect_connections
    ask(client, token, "pengembalian barang dalam 7 hari")
    assert seen["idle_in_transaction"] == 0


# --- isolation: retrieval and conversations never cross Businesses ---

SECRET_B = "Rahasia gudang cabang B: kode brankas 99887766"


def _two_businesses_with_b_secret(client):
    token_a = signup(client, "Toko A", "a@example.com").json()["access_token"]
    token_b = signup(client, "Toko B", "b@example.com").json()["access_token"]
    assert upload(client, token_a).status_code == 201
    assert upload(client, token_b, "rahasia.txt", SECRET_B).status_code == 201
    return token_a, token_b


def _assert_a_never_sees_b(client, fake_models, token_a):
    # A asks the exact words of B's secret chunk: B's chunk is the nearest neighbour overall.
    events = ask(client, token_a, SECRET_B)
    # The question itself is A's own text and legitimately reaches the rewrite and grader
    # prompts. What must never happen is B's chunk arriving as retrieved CONTEXT, or in a reply.
    contexts = []
    for call in fake_models.calls:
        for opening, closing in (("<konteks>", "</konteks>"), ("KONTEKS:", "PERTANYAAN:")):
            if opening in call:
                contexts.append(call.split(opening, 1)[1].split(closing, 1)[0])
    everything = json.dumps(events) + "\n".join(contexts)
    assert "99887766" not in everything
    assert "brankas" not in everything


def test_retrieval_is_isolated_between_businesses_with_rls(client, fake_models):
    token_a, _ = _two_businesses_with_b_secret(client)
    _assert_a_never_sees_b(client, fake_models, token_a)


def test_retrieval_is_isolated_by_application_filter_without_rls(client, fake_models, rls_bypassed):
    token_a, _ = _two_businesses_with_b_secret(client)
    _assert_a_never_sees_b(client, fake_models, token_a)


@pytest.mark.parametrize("bypass_rls", [False, True], ids=["with-rls", "app-filter-only"])
def test_conversations_and_unanswered_questions_are_isolated(client, fake_models, request, bypass_rls):
    if bypass_rls:
        request.getfixturevalue("rls_bypassed")
    token_a, token_b = _two_businesses_with_b_secret(client)
    conversation_a = ask(client, token_a, "pengembalian barang")[0][1]["conversation_id"]
    ask(client, token_a, "diskon mahasiswa kampus")

    # B cannot continue A's conversation, and sees none of A's unanswered questions.
    res = client.post(
        "/conversations/messages", json={"message": "halo", "conversation_id": conversation_a}, headers=auth(token_b)
    )
    assert res.status_code == 404
    assert client.get("/unanswered-questions", headers=auth(token_b)).json() == []
    assert len(client.get("/unanswered-questions", headers=auth(token_a)).json()) == 1


# --- ThinkFilter ---


def run_filter(*pieces: str) -> str:
    f = ThinkFilter()
    return "".join(f.feed(p) for p in pieces) + f.flush()


def test_think_filter_passes_plain_text_through():
    assert run_filter("Halo ", "kak, ", "ada yang bisa dibantu?") == "Halo kak, ada yang bisa dibantu?"


def test_think_filter_drops_reasoning_blocks_even_when_tags_are_split():
    assert run_filter("<think>mikir dulu</think>Jawaban") == "Jawaban"
    assert run_filter("<thi", "nk>mikir ", "dulu</th", "ink>Jawab", "an") == "Jawaban"
    assert run_filter("A <think>x</think>B <think>y</think>C") == "A B C"


def test_think_filter_keeps_lookalike_text_and_drops_unclosed_reasoning():
    assert run_filter("1 < 2 dan 3 > 2") == "1 < 2 dan 3 > 2"
    assert run_filter("Jawaban <think>belum selesai") == "Jawaban "
