"""Scoring helpers shared by run_eval.py and tests/test_eval_dataset.py.

Kept free of network and database access so the dataset can be validated offline.
"""

import re

# An answered reply that is really a refusal ("maaf, saya tidak tahu"): the graph let it
# through as answered=True, so it would never be logged as an Unanswered Question.
_REFUSAL_PATTERNS = [
    "maaf",
    "tidak tahu",
    "belum punya informasi",
    "tidak memiliki informasi",
    "tidak ada informasi",
    "tidak tercantum",
    "tidak disebutkan",
    "tidak dijelaskan",
    "i don't know",
    "i do not know",
    "no information",
    "not mentioned",
]


def normalise(text: str) -> str:
    """Lowercase, unify dashes and whitespace so '2–4', '2-4' and '2 - 4' compare alike."""
    unified = text.lower().replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", unified).strip()


def is_correct(answer: str, expect: list[list[str]]) -> bool:
    """AND over groups, OR within a group, so paraphrases and Indonesian/English both pass."""
    haystack = normalise(answer)
    return all(any(normalise(alternative) in haystack for alternative in group) for group in expect)


_ENGLISH_WORDS = {
    "sorry", "i", "don't", "do", "not", "have", "the", "you", "your", "to", "with", "that",
    "information", "admin", "connect", "help", "can", "would", "like", "about", "unfortunately",
}
_INDONESIAN_WORDS = {
    "maaf", "kak", "saya", "belum", "tidak", "mau", "hubungkan", "dengan", "informasi", "tentang",
    "supaya", "dibantu", "langsung", "yang", "untuk", "kami",
}


def answered_in_english(text: str) -> bool:
    """Rough check that a reply is English: several English function words, no Indonesian ones.

    Good enough for the one thing it is used for (does the decline follow an English Visitor's
    language?); it is not a language detector.
    """
    words = set(re.findall(r"[a-z']+", normalise(text)))
    return len(words & _ENGLISH_WORDS) >= 3 and not (words & _INDONESIAN_WORDS)


def readable_in_english(text: str) -> bool:
    """True when an English Visitor can read the reply: it holds English sentences, whether or
    not it also holds Indonesian (the bilingual fallback does). Stricter than 'no Indonesian
    words' on purpose; use answered_in_english when the reply must be English only."""
    return len(set(re.findall(r"[a-z']+", normalise(text))) & _ENGLISH_WORDS) >= 3


def contains_phrase(text: str, phrase: str) -> bool:
    """Whole-word match: 'member' must not match inside Indonesian 'memberikan'."""
    pattern = r"(?<!\w)" + re.escape(normalise(phrase)) + r"(?!\w)"
    return re.search(pattern, normalise(text)) is not None


def looks_like_refusal(answer: str) -> bool:
    haystack = normalise(answer)
    return any(pattern in haystack for pattern in _REFUSAL_PATTERNS)


def first_evidence_rank(chunk_texts: list[str], gold: list[str]) -> int | None:
    """1-based rank of the first chunk holding ANY gold phrase, or None if none does.

    Recall@k only says "was it in the top k". The rank also shows whether a change moved the
    evidence from 4th place to 1st, which matters long before it falls out of the top k.
    """
    phrases = [normalise(g) for g in gold]
    for rank, text in enumerate(chunk_texts, start=1):
        if any(phrase in normalise(text) for phrase in phrases):
            return rank
    return None


def evidence_found(chunk_texts: list[str], gold: list[str]) -> bool:
    """True when EVERY gold phrase occurs in the retrieved chunks.

    Gold is an evidence phrase, not a chunk id, so the label survives re-chunking.
    A phrase cut across two chunks counts as missed: that is the signal bad chunking
    should produce.
    """
    haystack = normalise(" ".join(chunk_texts))
    return all(normalise(phrase) in haystack for phrase in gold)
