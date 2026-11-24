"""The single choke point for LLM and embedding access.

Everything else calls `models.embed_documents/embed_query/get_chat_model`, never
a provider SDK directly. The provider can be swapped here without touching the
graph, and tests monkeypatch these functions so they never call the network.
"""

import time
from collections.abc import Callable, Iterator
from functools import lru_cache
from typing import TypeVar

from langchain_core.embeddings import Embeddings
from langchain_core.runnables import Runnable
from langchain_core.messages import BaseMessage

from app.config import EMBEDDING_DIM, get_settings, require


T = TypeVar("T")

# The free NVIDIA tier answers bursts with HTTP 429. Retry a few times with backoff
# before giving up, so a brief rate limit does not turn into an error for a Visitor.
RATE_LIMIT_RETRY_DELAYS = (2.0, 5.0, 10.0)


class ModelError(Exception):
    """The model provider failed or returned something unusable."""


def _is_rate_limited(exc: Exception) -> bool:
    return "429" in str(exc) or "too many requests" in str(exc).lower()


def _call_with_retry(call: Callable[[], T]) -> T:
    for delay in (*RATE_LIMIT_RETRY_DELAYS, None):
        try:
            return call()
        except Exception as exc:
            if delay is None or not _is_rate_limited(exc):
                raise
            time.sleep(delay)
    raise AssertionError("unreachable")


@lru_cache
def get_embeddings() -> Embeddings:
    from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

    settings = get_settings()
    return NVIDIAEmbeddings(
        model=require(settings.embedding_model, "EMBEDDING_MODEL"),
        api_key=require(settings.nvidia_api_key, "NVIDIA_API_KEY"),
        truncate="END",
    )


@lru_cache
def get_chat_model() -> Runnable:
    from langchain_nvidia_ai_endpoints import ChatNVIDIA

    settings = get_settings()
    llm = ChatNVIDIA(
        model=require(settings.llm_model, "LLM_MODEL"),
        api_key=require(settings.nvidia_api_key, "NVIDIA_API_KEY"),
        temperature=0.2,
        max_tokens=1024,
    )
    # Reasoning models spend seconds (and the token budget) thinking before the first
    # answer token: measured ~8s time-to-first-token and occasional empty answers.
    # Grounded FAQ answers do not need it, so thinking is switched off.
    return llm.with_thinking_mode(enabled=False)


def _check_dimension(vectors: list[list[float]]) -> list[list[float]]:
    for vector in vectors:
        if len(vector) != EMBEDDING_DIM:
            raise ModelError(
                f"Embedding model returned {len(vector)} dimensions but the database "
                f"column is {EMBEDDING_DIM}. Pick a matching EMBEDDING_MODEL or migrate "
                "the column and re-embed all Knowledge (see EMBEDDING_DIM in app/config.py)."
            )
    return vectors


def embed_documents(texts: list[str]) -> list[list[float]]:
    try:
        return _check_dimension(_call_with_retry(lambda: get_embeddings().embed_documents(texts)))
    except ModelError:
        raise
    except Exception as exc:  # provider/network errors
        raise ModelError(f"Embedding request failed: {exc}") from exc


def embed_query(text: str) -> list[float]:
    try:
        return _check_dimension([_call_with_retry(lambda: get_embeddings().embed_query(text))])[0]
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"Embedding request failed: {exc}") from exc


def chat_invoke(messages: list[BaseMessage]) -> str:
    """One non-streamed chat completion, returned as plain text."""
    try:
        return str(_call_with_retry(lambda: get_chat_model().invoke(messages)).content)
    except Exception as exc:
        raise ModelError(f"Chat request failed: {exc}") from exc


def chat_stream(messages: list[BaseMessage]) -> Iterator[str]:
    """Streamed chat completion, yielded as text pieces.

    A rate limit is retried only before the first piece was yielded; once text has
    reached the caller, restarting would duplicate it.
    """
    delays = iter(RATE_LIMIT_RETRY_DELAYS)
    while True:
        started = False
        try:
            for chunk in get_chat_model().stream(messages):
                started = True
                yield str(chunk.content)
            return
        except Exception as exc:
            delay = next(delays, None)
            if started or delay is None or not _is_rate_limited(exc):
                raise ModelError(f"Chat request failed: {exc}") from exc
            time.sleep(delay)
