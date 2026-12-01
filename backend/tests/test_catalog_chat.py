"""The bot's catalog tool inside the conversation graph (fake model, real database)."""

import re

import pytest
from sqlalchemy import text

from app.rag.graph import CATALOG_PLANNER_PROMPT

from .test_auth_api import auth, signup
from .test_catalog_search import CSV
from .test_conversations import answer_text, ask
from .test_knowledge import upload
from .test_products_api import upload_csv

PLANNER = CATALOG_PLANNER_PROMPT[:30]


def planner_calls(fake) -> list[str]:
    return [call for call in fake.calls if call.startswith(PLANNER)]


def katalog_blocks(fake) -> list[str]:
    return [call for call in fake.calls if "KATALOG (" in call]


def reasons(owner_engine) -> list[str]:
    with owner_engine.connect() as conn:
        return list(conn.execute(text("SELECT reason FROM unanswered_question ORDER BY created_at")).scalars())


@pytest.fixture
def token(client, fake_models):
    token = signup(client, "Toko Cari", "cari@example.com").json()["access_token"]
    assert upload_csv(client, token, CSV).status_code == 200
    return token


def ask_with_tool(client, fake, token, message, **tool_args):
    fake.tool_call = tool_args or None
    return ask(client, token, message)


# --- the central cases: in stock, sold out, no such variant, no such product ---


def test_a_product_question_is_answered_from_the_catalog(client, fake_models, token, owner_engine):
    events = ask_with_tool(client, fake_models, token, "ada rok hitam ukuran M?", category="rok", color="hitam", size="M")
    assert events[-1][1]["answered"] is True
    answer = answer_text(events)
    assert "hitam M: tersedia" in answer and "Rp179.000" in answer
    assert reasons(owner_engine) == []  # a normal answer leaves no trace in Unanswered Question


def test_a_sold_out_variant_is_reported_as_habis(client, fake_models, token):
    events = ask_with_tool(client, fake_models, token, "rok hitam L ada?", category="rok", color="hitam", size="L")
    assert "hitam L: habis" in answer_text(events)


def test_a_missing_variant_is_stated_with_the_alternatives_and_is_not_a_demand_signal(
    client, fake_models, token, owner_engine
):
    events = ask_with_tool(client, fake_models, token, "rok hitam XL ada?", category="rok", color="hitam", size="XL")
    answer = answer_text(events)
    assert "Tidak ada Variant yang sesuai" in answer
    assert "hitam S" in answer and "hitam M" in answer  # what does exist is offered
    assert reasons(owner_engine) == []


def test_a_product_the_shop_does_not_sell_is_answered_and_recorded_as_demand(
    client, fake_models, token, owner_engine
):
    events = ask_with_tool(client, fake_models, token, "ada jaket kulit?", keyword="jaket")
    assert events[-1][1]["answered"] is True  # an answer, not a refusal
    assert "tidak ada Product jenis itu" in answer_text(events)
    assert reasons(owner_engine) == ["product_not_found"]
    logged = client.get("/unanswered-questions", headers=auth(token)).json()
    assert [(q["question"], q["reason"]) for q in logged] == [("ada jaket kulit?", "product_not_found")]


def test_a_numeric_size_from_the_model_still_reaches_the_catalog(client, fake_models, token):
    """Regression: the real model sends trouser sizes as numbers; that used to be dropped silently."""
    csv = "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\nCelana Chino Pria,celana,pria,199000,,,krem,32,6\n"
    upload_csv(client, token, csv)
    events = ask_with_tool(client, fake_models, token, "celana chino ukuran 32 ada?", category="celana", size=32)
    answer = answer_text(events)
    assert "krem 32: tersedia" in answer and "Rp199.000" in answer


def test_english_wording_is_mapped_to_the_stored_spelling(client, fake_models, token):
    events = ask_with_tool(client, fake_models, token, "Do you have a black skirt in size M?", category="rok", color="black", size="m")
    assert "hitam M: tersedia" in answer_text(events)


# --- when the catalog is NOT used ---


def test_a_policy_question_does_not_touch_the_catalog(client, fake_models, token):
    assert upload(client, token).status_code == 201  # the FAQ text
    events = ask(client, token, "pengembalian barang dalam 7 hari")  # tool_call is None: the model declines to search
    assert len(planner_calls(fake_models)) == 1  # it was asked...
    assert katalog_blocks(fake_models) == []  # ...and chose not to
    assert events[-1][1]["answered"] is True and "7 hari" in answer_text(events)


@pytest.mark.parametrize("args", [{}, {"category": "sepatu"}, {"keyword": "apa"}, {"keyword": "%"}])
def test_an_unusable_tool_call_is_ignored_not_turned_into_a_catalog_dump(client, fake_models, token, args):
    fake_models.tool_call = args
    events = ask(client, token, "diskon mahasiswa kampus")
    assert katalog_blocks(fake_models) == []
    assert events[-1][1]["answered"] is False  # falls through to the Knowledge path and declines


def test_a_business_without_products_never_pays_for_the_planner_call(client, fake_models):
    token = signup(client, "Toko Teks", "teks@example.com").json()["access_token"]
    assert upload(client, token).status_code == 201
    ask(client, token, "pengembalian barang dalam 7 hari")
    assert planner_calls(fake_models) == []


# --- catalog and Knowledge together ---


def test_a_mixed_question_uses_both_when_the_knowledge_is_sufficient(client, fake_models, token):
    assert upload(client, token).status_code == 201
    events = ask_with_tool(client, fake_models, token, "rok hitam M ada? returnya gimana, 7 hari?", category="rok", color="hitam", size="M")
    answer = answer_text(events)
    assert "Menurut katalog" in answer and "Menurut informasi toko" in answer


def test_knowledge_the_grader_rejects_is_kept_out_of_a_catalog_answer(client, fake_models, token):
    assert upload(client, token).status_code == 201
    fake_models.grade_verdict = "TIDAK"
    events = ask_with_tool(client, fake_models, token, "rok hitam M ada? returnya gimana, 7 hari?", category="rok", color="hitam", size="M")
    answer = answer_text(events)
    assert "Menurut katalog" in answer and "Menurut informasi toko" not in answer


# --- what reaches the model ---


def test_the_planner_sees_only_this_businesses_real_spellings(client, fake_models, token):
    ask_with_tool(client, fake_models, token, "ada rok hitam?", category="rok")
    (planner,) = planner_calls(fake_models)
    assert "Warna: " in planner and "hitam" in planner and "merah muda" in planner
    assert "ALL SIZE" in planner and "aksesoris" in planner


def test_stock_numbers_never_reach_the_answer_prompt(client, fake_models, token):
    ask_with_tool(client, fake_models, token, "rok hitam?", category="rok", color="hitam")
    (block,) = katalog_blocks(fake_models)
    variant_lines = [line for line in block.splitlines() if "Variant" in line or "Sesuai" in line]
    assert variant_lines and all(re.search(r": \d", line) is None for line in variant_lines)


def test_the_catalog_rules_are_added_to_the_prompt_only_when_there_is_a_catalog_result(client, fake_models, token):
    assert upload(client, token).status_code == 201
    ask(client, token, "pengembalian barang dalam 7 hari")  # no tool call
    answer_calls = [c for c in fake_models.calls if c.startswith("Kamu adalah asisten") and "KONTEKS:" in c]
    assert answer_calls and all("gunakan HANYA KATALOG" not in c for c in answer_calls)
    ask_with_tool(client, fake_models, token, "rok hitam?", category="rok")
    assert any("gunakan HANYA KATALOG" in c for c in fake_models.calls)


# --- failure ---


def test_a_failing_search_decision_is_an_error_and_is_recorded_not_a_misleading_i_dont_know(
    client, fake_models, token, owner_engine
):
    fake_models.fail_on_planner = True
    events = ask(client, token, "ada rok hitam ukuran M?")
    assert events[-1][0] == "error"
    assert reasons(owner_engine) == ["model_error"]


# --- isolation: Business A's Visitor must never see Business B's catalog ---

SECRET = "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\nJaket Rahasia,baju,pria,777000,Jaket internal,,hitam,M,5\n"


def _a_asks_about_b_secret(client, fake_models):
    token_a = signup(client, "Toko A", "a@example.com").json()["access_token"]
    token_b = signup(client, "Toko B", "b@example.com").json()["access_token"]
    upload_csv(client, token_a, CSV)
    upload_csv(client, token_b, SECRET)
    events = ask_with_tool(client, fake_models, token_a, "ada jaket?", keyword="jaket")
    everything = "\n".join(fake_models.calls) + answer_text(events)
    assert "Jaket Rahasia" not in everything and "777.000" not in everything
    assert "tidak ada Product jenis itu" in answer_text(events)  # for A there is no jaket


def test_catalog_questions_are_isolated_between_businesses_with_rls(client, fake_models):
    _a_asks_about_b_secret(client, fake_models)


def test_catalog_questions_are_isolated_by_application_filter_without_rls(client, fake_models, rls_bypassed):
    _a_asks_about_b_secret(client, fake_models)


def test_the_planner_vocabulary_is_scoped_to_the_asking_business(client, fake_models):
    token_a = signup(client, "Toko A", "a@example.com").json()["access_token"]
    token_b = signup(client, "Toko B", "b@example.com").json()["access_token"]
    upload_csv(client, token_a, CSV)
    upload_csv(client, token_b, SECRET.replace("hitam", "ungu tua"))
    ask(client, token_a, "ada rok?")
    (planner,) = planner_calls(fake_models)
    assert "ungu tua" not in planner


def test_a_business_whose_only_product_has_no_variants_still_gets_catalog_answers(client, fake_models):
    token = signup(client, "Toko Tas", "tas@example.com").json()["access_token"]
    client.post(
        "/products",
        json={"name": "Tas Kanvas", "category": "aksesoris", "gender": "unisex", "price": 99000, "variants": []},
        headers=auth(token),
    )
    events = ask_with_tool(client, fake_models, token, "ada tas?", keyword="tas")
    assert len(planner_calls(fake_models)) == 1  # the planner was not skipped for lack of Variants
    assert "Tas Kanvas" in answer_text(events) and "Rp99.000" in answer_text(events)
