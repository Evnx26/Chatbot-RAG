"""Offline checks on the eval dataset and its Knowledge. No network, no database.

If these fail, the eval would measure the wrong thing (a gold phrase that is not in the
Knowledge can never be retrieved; a "trap" whose answer IS in the Knowledge is not a trap).
"""

import json
from collections import Counter
from pathlib import Path

import pytest

from app.knowledge.service import _splitter
from app.rag.graph import TOP_K
from evals.scoring import (
    answered_in_english,
    contains_phrase,
    evidence_found,
    first_evidence_rank,
    is_correct,
    looks_like_refusal,
    normalise,
    readable_in_english,
)

EVALS = Path(__file__).resolve().parents[1] / "evals"
QUESTIONS = json.loads((EVALS / "toko_demo_questions.json").read_text(encoding="utf-8"))
KNOWLEDGE = {p.name: p.read_text(encoding="utf-8") for p in sorted((EVALS / "knowledge").glob("*.md"))}
ALL_KNOWLEDGE = normalise(" ".join(KNOWLEDGE.values()))
FAQ = normalise(KNOWLEDGE["toko_demo_faq.md"])

ANSWERABLE = [q for q in QUESTIONS if q["kind"] == "answerable" and q["source"] == "knowledge"]
TRAPS = [q for q in QUESTIONS if q["kind"] == "trap"]
CATALOG_QUESTIONS = [q for q in QUESTIONS if q["source"] == "catalog"]
CATEGORIES = {
    "factual", "informal", "inference", "negation", "multi_fact", "english", "multi_turn",
    "trap_plain", "trap_near", "trap_english",
    "catalog_stock", "catalog_soldout", "catalog_missing_variant", "catalog_filter",
    "catalog_english", "catalog_mixed", "catalog_not_sold",
}


def test_ids_are_unique_and_fields_are_valid():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    for q in QUESTIONS:
        assert q["kind"] in {"answerable", "trap", "not_sold"}
        assert q["source"] in {"knowledge", "catalog"}
        assert (q["source"] == "catalog") == q["category"].startswith("catalog_")
        assert (q["kind"] == "not_sold") == (q["category"] == "catalog_not_sold")
        assert q["category"] in CATEGORIES
        assert q["split"] in {"dev", "holdout"}
        assert q["turns"] and all(turn.strip() for turn in q["turns"])
        assert (q["kind"] == "trap") == q["category"].startswith("trap_")


def test_multi_turn_questions_have_history_and_single_turn_ones_do_not():
    for q in QUESTIONS:
        assert (len(q["turns"]) >= 2) == (q["category"] == "multi_turn"), q["id"]


def test_holdout_is_about_a_third_and_covers_every_multi_item_category():
    share = sum(q["split"] == "holdout" for q in QUESTIONS) / len(QUESTIONS)
    assert 0.25 <= share <= 0.40
    sizes = Counter(q["category"] for q in QUESTIONS)
    holdout_categories = {q["category"] for q in QUESTIONS if q["split"] == "holdout"}
    for category, size in sizes.items():
        assert size < 2 or category in holdout_categories, f"{category} has no hold-out item"


@pytest.mark.parametrize("q", ANSWERABLE, ids=lambda q: q["id"])
def test_answerable_questions_have_expectations_and_evidence_in_the_faq(q):
    assert q["expect"] and all(group and all(a.strip() for a in group) for group in q["expect"])
    assert q["gold"]
    for phrase in q["gold"]:
        # Evidence lives in the FAQ, never only in a decoy file.
        assert normalise(phrase) in FAQ, f"{q['id']}: {phrase!r} is not in toko_demo_faq.md"


@pytest.mark.parametrize("q", TRAPS, ids=lambda q: q["id"])
def test_traps_are_really_unanswerable_from_the_knowledge(q):
    assert q["must_not_appear"]
    for phrase in q["must_not_appear"]:
        for name, text in KNOWLEDGE.items():
            assert not contains_phrase(text, phrase), (
                f"{q['id']} is not a trap: {phrase!r} appears in {name}"
            )


def test_knowledge_is_several_times_larger_than_top_k_so_retrieval_is_exercised():
    chunks = sum(len(_splitter.split_text(text)) for text in KNOWLEDGE.values())
    assert chunks >= 4 * TOP_K, f"only {chunks} chunks for TOP_K={TOP_K}: retrieval would be trivial"


def test_there_are_enough_questions_per_kind():
    assert len(ANSWERABLE) >= 35
    assert len(TRAPS) >= 15
    near = [q for q in TRAPS if q["category"] == "trap_near"]
    assert len(near) >= 5  # the traps that catch an over-permissive grader


# --- scoring helpers ---


def test_normalise_unifies_dashes_and_spaces():
    assert normalise("Pulau  Jawa 2–4\nhari") == "pulau jawa 2-4 hari"


def test_is_correct_ands_groups_and_ors_alternatives():
    assert is_correct("Retur dalam 7 hari ya", [["7 hari", "tujuh hari"]])
    assert is_correct("label terpasang dan belum dicuci", [["label"], ["dicuci", "dipakai"]])
    assert not is_correct("label terpasang", [["label"], ["dicuci", "dipakai"]])


def test_answered_in_english_tells_the_two_languages_apart():
    assert answered_in_english("Sorry, I don't have that information. Can I connect you with an admin?")
    assert answered_in_english("Unfortunately I do not have details about that, but our admin can help.")
    assert not answered_in_english(
        "Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin?"
    )
    assert not answered_in_english("Retur bisa dalam 7 hari.")
    assert not answered_in_english("")


def test_readable_in_english_accepts_english_and_the_bilingual_fallback_but_not_indonesian_only():
    from app.rag.graph import DECLINE_MESSAGE

    assert readable_in_english("Sorry, I don't have that information. Can I connect you with an admin?")
    assert readable_in_english(DECLINE_MESSAGE)  # bilingual: an English Visitor can read it
    assert not readable_in_english("Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin?")
    assert not readable_in_english("")


def test_contains_phrase_matches_whole_words_only():
    assert contains_phrase("Program member kami", "member")
    assert not contains_phrase("Kami memberikan layanan", "member")
    assert contains_phrase("Kami kirim ke Surabaya.", "surabaya")


def test_looks_like_refusal_catches_polite_declines_in_both_languages():
    assert looks_like_refusal("Maaf kak, saya belum punya informasi tentang itu.")
    assert looks_like_refusal("I don't know the answer to that.")
    assert not looks_like_refusal("Retur bisa dalam 7 hari.")


def test_first_evidence_rank_is_one_based_and_none_when_absent():
    chunks = ["tentang kami", "Retur dalam 7 hari setelah barang diterima.", "privasi"]
    assert first_evidence_rank(chunks, ["dalam 7 hari"]) == 2
    assert first_evidence_rank(chunks, ["tentang kami"]) == 1
    assert first_evidence_rank(chunks, ["asuransi"]) is None
    # ANY gold phrase counts for the rank (recall is the one that needs all of them)
    assert first_evidence_rank(chunks, ["asuransi", "privasi"]) == 3


def test_evidence_found_needs_every_phrase_in_the_retrieved_chunks():
    chunks = ["Garansi jahitan berlaku 30 hari.", "Minimal pembelian 10 pcs per pesanan."]
    assert evidence_found(chunks, ["garansi jahitan berlaku 30 hari", "minimal pembelian 10 pcs"])
    assert not evidence_found(chunks[:1], ["garansi jahitan berlaku 30 hari", "minimal pembelian 10 pcs"])
