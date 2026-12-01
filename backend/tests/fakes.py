"""Deterministic stand-ins for the model provider. Tests never call NVIDIA."""

import hashlib
import json
import math
import re

from app.config import EMBEDDING_DIM


def hashed_vector(text: str, dim: int = EMBEDDING_DIM) -> list[float]:
    """Bag-of-words embedding: each word hashes to one dimension, L2-normalised.

    Texts that share words get a small cosine distance, so retrieval really ranks.
    """
    vector = [0.0] * dim
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        bucket = int(hashlib.md5(word.encode()).hexdigest(), 16) % dim
        vector[bucket] += 1.0
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


class HashEmbeddings:
    """Mimics the two methods of langchain's Embeddings that the app uses."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [hashed_vector(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return hashed_vector(text)


# --- chat model ---

from collections.abc import Callable, Iterator  # noqa: E402
from typing import Any  # noqa: E402

from langchain_core.language_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult  # noqa: E402
from pydantic import Field  # noqa: E402

from app.rag.graph import (  # noqa: E402
    CATALOG_PLANNER_PROMPT,
    CONDENSE_PROMPT,
    DECLINE_MESSAGE,
    DECLINE_PROMPT,
    GRADE_PROMPT,
)


class ScriptedChat(BaseChatModel):
    """Answers each graph step differently and records every prompt it receives.

    - condense: returns the last question unchanged
    - grade: returns `grade_verdict`
    - answer: echoes the first retrieved chunk, so tests can see what was retrieved
    """

    grade_verdict: str = "YA"
    condense_text: str | None = None  # override the question rewrite ("" = empty rewrite)
    decline_text: str | None = None  # wording of the decline ("" = empty); None = the static message
    fail_on_decline: bool = False
    # Arguments of the search_catalog call the fake "model" makes; None = it chooses not to call it.
    tool_call: dict | None = None
    fail_on_planner: bool = False
    fail_on_answer: bool = False
    answer_text: str | None = None  # override the echoed answer (e.g. "" = empty answer)
    on_answer: Callable[[], None] | None = None
    calls: list[str] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted-fake"

    def _is_planner(self, messages: list[BaseMessage]) -> bool:
        return str(messages[0].content).startswith(CATALOG_PLANNER_PROMPT[:30])

    def _planner_tool_calls(self) -> list[dict]:
        if self.tool_call is None:
            return []
        return [{"name": "search_catalog", "args": self.tool_call, "id": "call-1", "type": "tool_call"}]

    def bind_tools(self, tools, **kwargs):  # the real tool model is patched in; this keeps BaseChatModel happy
        return self

    def _reply(self, messages: list[BaseMessage]) -> str:
        self.calls.append("\n".join(str(m.content) for m in messages))
        system = str(messages[0].content)
        last = str(messages[-1].content)
        if self._is_planner(messages):
            if self.fail_on_planner:
                raise RuntimeError("provider exploded while planning the catalog search")
            return ""
        if system.startswith(CONDENSE_PROMPT[:30]):
            if self.condense_text is not None:
                return self.condense_text
            return last.rsplit("Pertanyaan terakhir:", 1)[-1].strip()
        if system.startswith(GRADE_PROMPT[:30]):
            return self.grade_verdict
        if system.startswith(DECLINE_PROMPT[:30]):
            if self.fail_on_decline:
                raise RuntimeError("provider exploded while wording the decline")
            return DECLINE_MESSAGE if self.decline_text is None else self.decline_text
        if self.fail_on_answer:
            raise RuntimeError("provider exploded")
        if self.on_answer:
            self.on_answer()
        if self.answer_text is not None:
            return self.answer_text
        parts = []
        if "KATALOG (" in last:  # echo the catalog block so tests can see exactly what was handed over
            parts.append("Menurut katalog: " + last.split("):\n", 1)[1].split("\n\nKONTEKS:", 1)[0].split("\n\nPERTANYAAN:", 1)[0])
        if "KONTEKS:\n" in last:
            context = last.split("KONTEKS:\n", 1)[-1].split("\n\nPERTANYAAN:", 1)[0]
            parts.append("Menurut informasi toko: " + context.split("\n\n[", 1)[0].removeprefix("[1] "))
        return " | ".join(parts)

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        text = self._reply(messages)
        calls = self._planner_tool_calls() if self._is_planner(messages) else []
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text, tool_calls=calls))])

    def _stream(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs: Any) -> Iterator[ChatGenerationChunk]:
        text = self._reply(messages)
        if self._is_planner(messages):
            # LangGraph's "messages" mode routes invoke() through here; tool calls travel as chunks.
            chunks = [
                {"name": c["name"], "args": json.dumps(c["args"]), "id": c["id"], "index": 0}
                for c in self._planner_tool_calls()
            ]
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=chunks))
            return
        for word in text.split(" "):
            yield ChatGenerationChunk(message=AIMessageChunk(content=word + " "))
