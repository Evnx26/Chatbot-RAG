"""The single choke point for LLM and embedding access.

Everything else calls `models.embed_documents/embed_query/get_chat_model`, never
a provider SDK directly. The provider can be swapped here without touching the
graph, and tests monkeypatch these functions so they never call the network.
"""

import array
import hashlib
import time
from collections.abc import Callable, Iterator
from functools import lru_cache
from pathlib import Path
from typing import TypeVar

from langchain_core.embeddings import Embeddings
from langchain_core.messages import BaseMessage
from langchain_core.runnables import Runnable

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
def _base_chat_model():
    from langchain_nvidia_ai_endpoints import ChatNVIDIA

    settings = get_settings()
    return ChatNVIDIA(
        model=require(settings.llm_model, "LLM_MODEL"),
        api_key=require(settings.nvidia_api_key, "NVIDIA_API_KEY"),
        temperature=0.2,
        max_tokens=1024,
    )


@lru_cache
def get_chat_model() -> Runnable:
    # Reasoning models spend seconds (and the token budget) thinking before the first
    # answer token: measured ~8s time-to-first-token and occasional empty answers.
    # Grounded FAQ answers do not need it, so thinking is switched off.
    return _base_chat_model().with_thinking_mode(enabled=False)


def get_chat_tool_model(tools: list) -> Runnable:
    """The same model with tools bound and thinking still off.

    ORDER MATTERS. bind_tools on get_chat_model() succeeds but silently drops thinking_mode
    (verified against the installed langchain_core: the resulting kwargs hold only tools and
    tool_choice), so every tool decision would run with reasoning on again. Binding the tools
    on the base model first and the thinking flag last keeps both.
    """
    return _base_chat_model().bind_tools(tools).bind(thinking_mode=False)


def _check_dimension(vectors: list[list[float]]) -> list[list[float]]:
    for vector in vectors:
        if len(vector) != EMBEDDING_DIM:
            raise ModelError(
                f"Embedding model returned {len(vector)} dimensions but the database "
                f"column is {EMBEDDING_DIM}. Pick a matching EMBEDDING_MODEL or migrate "
                "the column and re-embed all Knowledge (see EMBEDDING_DIM in app/config.py)."
            )
    return vectors


# --- optional on-disk embedding cache (dev/eval only; off unless EMBEDDING_CACHE_DIR is set) ---
#
# Repeated eval runs embed the same few hundred texts every time, which burns the free-tier
# rate limit and slows every step down. The key includes the model id AND whether the text
# was embedded as a passage or a query: asymmetric models give different vectors for the
# two, and serving a passage vector for a query silently degrades retrieval.


def _cache_file(kind: str, text: str) -> Path | None:
    settings = get_settings()
    if not settings.embedding_cache_dir:
        return None
    key = f"{settings.embedding_model or ''}\x00{kind}\x00{text}".encode()
    return Path(settings.embedding_cache_dir) / f"{hashlib.sha256(key).hexdigest()}.f32"


def _cache_read(path: Path | None) -> list[float] | None:
    if path is None or not path.is_file():
        return None
    data = path.read_bytes()
    if len(data) != EMBEDDING_DIM * 4:  # corrupt or from another dimension: ignore it
        return None
    values = array.array("f")
    values.frombytes(data)
    return values.tolist()


def _cache_write(path: Path | None, vector: list[float]) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(array.array("f", vector).tobytes())
    temporary.replace(path)  # atomic: a concurrent reader never sees half a vector


def embed_documents(texts: list[str]) -> list[list[float]]:
    results = [_cache_read(_cache_file("passage", text)) for text in texts]
    missing = [index for index, vector in enumerate(results) if vector is None]
    if missing:
        try:
            fresh = _check_dimension(
                _call_with_retry(lambda: get_embeddings().embed_documents([texts[i] for i in missing]))
            )
        except ModelError:
            raise
        except Exception as exc:  # provider/network errors
            raise ModelError(f"Embedding request failed: {exc}") from exc
        for index, vector in zip(missing, fresh, strict=True):
            results[index] = vector
            _cache_write(_cache_file("passage", texts[index]), vector)
    return results


def embed_query(text: str) -> list[float]:
    path = _cache_file("query", text)
    cached = _cache_read(path)
    if cached is not None:
        return cached
    try:
        vector = _check_dimension([_call_with_retry(lambda: get_embeddings().embed_query(text))])[0]
    except ModelError:
        raise
    except Exception as exc:
        raise ModelError(f"Embedding request failed: {exc}") from exc
    _cache_write(path, vector)
    return vector


def chat_invoke(messages: list[BaseMessage]) -> str:
    """One non-streamed chat completion, returned as plain text."""
    try:
        return str(_call_with_retry(lambda: get_chat_model().invoke(messages)).content)
    except Exception as exc:
        raise ModelError(f"Chat request failed: {exc}") from exc


def chat_tool_calls(messages: list[BaseMessage], tools: list) -> list[dict]:
    """Let the model decide whether to call one of `tools`. Returns the calls it asked for
    ({"name": ..., "args": {...}}), or an empty list when it chose to answer without one."""
    try:
        reply = _call_with_retry(lambda: get_chat_tool_model(tools).invoke(messages))
        return [{"name": call["name"], "args": call.get("args") or {}} for call in (reply.tool_calls or [])]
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
