"""The catalog half of the eval dataset, checked offline against the real demo catalog.

Each catalog question carries `search`: the tool arguments a correct bot would use. Running them
here proves the expected answer can be derived from what the tool returns (so a failing eval row is
the bot's fault, not a wrong label) and that forbidden phrases cannot come from a correct search.
"""

import json
import uuid
from pathlib import Path

import pytest

from app import db
from app.catalog.search import SearchCatalogArgs, catalog_vocabulary, format_for_prompt, normalize_args, search_catalog
from app.seed import CATALOG_CSV
from evals.scoring import normalise

from .test_auth_api import auth, signup
from .test_products_api import upload_csv

EVALS = Path(__file__).resolve().parents[1] / "evals"
QUESTIONS = json.loads((EVALS / "toko_demo_questions.json").read_text(encoding="utf-8"))
CATALOG_QUESTIONS = [q for q in QUESTIONS if q["source"] == "catalog"]
FAQ = normalise((EVALS / "knowledge" / "toko_demo_faq.md").read_text(encoding="utf-8"))


@pytest.fixture
def demo_shop(client):
    token = signup(client, "Toko Eval", "eval@example.com").json()["access_token"]
    assert upload_csv(client, token, CATALOG_CSV.read_text(encoding="utf-8")).status_code == 200
    return uuid.UUID(client.get("/auth/me", headers=auth(token)).json()["business"]["id"])


def tool_result(shop, search):
    with db.business_scope(shop) as session:
        args = normalize_args(SearchCatalogArgs(**search), catalog_vocabulary(session, shop))
        return search_catalog(session, shop, args)


@pytest.mark.parametrize("q", CATALOG_QUESTIONS, ids=lambda q: q["id"])
def test_the_expected_answer_is_derivable_from_the_tool_result(demo_shop, q):
    result = tool_result(demo_shop, q["search"])
    evidence = normalise(format_for_prompt(result) + " " + FAQ)
    for group in q["expect"]:
        assert any(normalise(alternative) in evidence for alternative in group), (
            f"{q['id']}: none of {group} can be derived from the catalog text or the FAQ"
        )


@pytest.mark.parametrize("q", [q for q in CATALOG_QUESTIONS if q["forbid"]], ids=lambda q: q["id"])
def test_forbidden_phrases_cannot_come_from_a_correct_search(demo_shop, q):
    text = normalise(format_for_prompt(tool_result(demo_shop, q["search"])))
    for phrase in q["forbid"]:
        assert normalise(phrase) not in text, f"{q['id']}: {phrase!r} is in the correct tool result"


@pytest.mark.parametrize("q", CATALOG_QUESTIONS, ids=lambda q: q["id"])
def test_only_not_sold_questions_are_demand_signals(demo_shop, q):
    assert tool_result(demo_shop, q["search"]).product_not_found == (q["kind"] == "not_sold")


def test_a_sold_out_question_really_is_sold_out_in_the_demo_catalog(demo_shop):
    for q in (q for q in CATALOG_QUESTIONS if q["category"] == "catalog_soldout"):
        hits = tool_result(demo_shop, q["search"]).products
        matched = [v for h in hits for v in h.matched]
        assert matched and all(v.availability == "habis" for v in matched), q["id"]


def test_the_catalog_set_covers_in_stock_sold_out_missing_and_not_sold():
    kinds = {q["category"] for q in CATALOG_QUESTIONS}
    assert {"catalog_stock", "catalog_soldout", "catalog_missing_variant", "catalog_not_sold"} <= kinds
    assert len(CATALOG_QUESTIONS) >= 30
    assert {q["split"] for q in CATALOG_QUESTIONS} == {"dev", "holdout"}


def test_the_faq_and_the_catalog_agree_on_skirt_sizes():
    """A past demo-data conflict: the FAQ said every skirt is all size while the catalog sells S/M/L."""
    assert "rok plisket berukuran all size" in FAQ
    assert "rok mini denim dan rok span midi tersedia ukuran s, m, dan l" in FAQ
