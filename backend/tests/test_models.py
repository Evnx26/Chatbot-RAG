import pytest
from langchain_core.messages import HumanMessage

from app.ai import models


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    slept = []
    monkeypatch.setattr(models.time, "sleep", slept.append)
    return slept


class FlakyEmbeddings:
    def __init__(self, failures: int, error: Exception):
        self.failures, self.error, self.calls = failures, error, 0

    def embed_query(self, text):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error
        return [0.1] * models.EMBEDDING_DIM


def test_rate_limit_is_retried_with_backoff_then_succeeds(monkeypatch, no_sleep):
    embeddings = FlakyEmbeddings(2, Exception("[429] Too Many Requests"))
    monkeypatch.setattr(models, "get_embeddings", lambda: embeddings)
    assert len(models.embed_query("halo")) == models.EMBEDDING_DIM
    assert embeddings.calls == 3
    assert no_sleep == [2.0, 5.0]


def test_rate_limit_gives_up_after_the_last_retry(monkeypatch, no_sleep):
    embeddings = FlakyEmbeddings(99, Exception("[429] Too Many Requests"))
    monkeypatch.setattr(models, "get_embeddings", lambda: embeddings)
    with pytest.raises(models.ModelError):
        models.embed_query("halo")
    assert embeddings.calls == len(models.RATE_LIMIT_RETRY_DELAYS) + 1


def test_other_errors_are_not_retried(monkeypatch, no_sleep):
    embeddings = FlakyEmbeddings(99, ConnectionError("provider down"))
    monkeypatch.setattr(models, "get_embeddings", lambda: embeddings)
    with pytest.raises(models.ModelError):
        models.embed_query("halo")
    assert embeddings.calls == 1
    assert no_sleep == []


class StreamingChat:
    """Fails with 429 `failures` times, optionally after already emitting a piece."""

    def __init__(self, failures: int, emit_first: bool = False):
        self.failures, self.emit_first, self.attempts = failures, emit_first, 0

    def stream(self, messages):
        from langchain_core.messages import AIMessageChunk

        self.attempts += 1
        if self.emit_first:
            yield AIMessageChunk(content="sebagian ")
        if self.attempts <= self.failures:
            raise Exception("[429] Too Many Requests")
        yield AIMessageChunk(content="selesai")


def test_stream_retries_a_rate_limit_that_happens_before_any_text(monkeypatch):
    chat = StreamingChat(failures=1)
    monkeypatch.setattr(models, "get_chat_model", lambda: chat)
    assert "".join(models.chat_stream([HumanMessage("halo")])) == "selesai"
    assert chat.attempts == 2


def test_stream_does_not_retry_after_text_was_already_sent(monkeypatch):
    chat = StreamingChat(failures=1, emit_first=True)
    monkeypatch.setattr(models, "get_chat_model", lambda: chat)
    received = []
    with pytest.raises(models.ModelError):
        for piece in models.chat_stream([HumanMessage("halo")]):
            received.append(piece)
    assert received == ["sebagian "]  # no duplicated text from a restarted stream
    assert chat.attempts == 1


# --- tool calling ---


def test_the_tool_model_keeps_thinking_off(monkeypatch):
    """bind_tools on the thinking-off model silently drops thinking_mode. The tool model must
    keep BOTH, or every tool decision runs with reasoning switched back on."""
    from langchain_core.tools import tool

    from app.config import get_settings

    @tool
    def cari(kata: str) -> str:
        """Cari produk."""
        return kata

    monkeypatch.setenv("NVIDIA_API_KEY", "nvapi-dummy-no-network-needed")
    monkeypatch.setenv("LLM_MODEL", "nvidia/nemotron-3-ultra-550b-a55b")
    get_settings.cache_clear()
    models._base_chat_model.cache_clear()
    try:
        bound = models.get_chat_tool_model([cari])
    finally:
        get_settings.cache_clear()
        models._base_chat_model.cache_clear()
    assert bound.kwargs["thinking_mode"] is False
    assert "tools" in bound.kwargs


class ToolReply:
    def __init__(self, calls):
        self.tool_calls = calls


class FakeToolModel:
    def __init__(self, calls=None, failures=0):
        self.calls, self.failures, self.invocations = calls or [], failures, 0

    def invoke(self, messages):
        self.invocations += 1
        if self.invocations <= self.failures:
            raise Exception("[429] Too Many Requests")
        return ToolReply(self.calls)


def test_chat_tool_calls_returns_name_and_args(monkeypatch):
    fake = FakeToolModel([{"name": "search_catalog", "args": {"color": "hitam"}, "id": "1"}])
    monkeypatch.setattr(models, "get_chat_tool_model", lambda tools: fake)
    assert models.chat_tool_calls([HumanMessage("ada rok hitam?")], []) == [
        {"name": "search_catalog", "args": {"color": "hitam"}}
    ]


def test_no_tool_call_is_an_empty_list(monkeypatch):
    monkeypatch.setattr(models, "get_chat_tool_model", lambda tools: FakeToolModel([]))
    assert models.chat_tool_calls([HumanMessage("berapa ongkir?")], []) == []


def test_tool_calls_retry_a_rate_limit_and_wrap_other_errors(monkeypatch, no_sleep):
    flaky = FakeToolModel([{"name": "search_catalog", "args": {}}], failures=1)
    monkeypatch.setattr(models, "get_chat_tool_model", lambda tools: flaky)
    assert len(models.chat_tool_calls([HumanMessage("x")], [])) == 1
    assert flaky.invocations == 2 and no_sleep == [2.0]

    class Boom:
        def invoke(self, messages):
            raise ConnectionError("provider down")

    monkeypatch.setattr(models, "get_chat_tool_model", lambda tools: Boom())
    with pytest.raises(models.ModelError):
        models.chat_tool_calls([HumanMessage("x")], [])
