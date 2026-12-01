"""Conversation turn orchestration: persist, run the graph, stream, persist the result.

DB work happens in short `business_scope`s (prepare / finish). No connection is
held while the graph runs, because LLM calls are slow.
"""

import json
import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass

from sqlalchemy import select

from app import db
from app.ai.models import ModelError
from app.models import Admin, Conversation, Message, UnansweredQuestion
from app.rag.graph import conversation_graph
from app.security import AuthContext

logger = logging.getLogger(__name__)

HISTORY_MESSAGES = 6  # last 3 turns


class Unauthorized(Exception):
    """The token's Admin no longer exists in its Business."""


class ConversationNotFound(Exception):
    pass


@dataclass(frozen=True)
class Turn:
    business_id: uuid.UUID
    conversation_id: uuid.UUID
    question: str
    history: list[tuple[str, str]]


def prepare_turn(auth: AuthContext, question: str, conversation_id: uuid.UUID | None) -> Turn:
    """Validate the caller, find or create the Conversation, store the question."""
    with db.business_scope(auth.business_id) as session:
        admin = session.scalar(
            select(Admin.id).where(Admin.id == auth.admin_id, Admin.business_id == auth.business_id)
        )
        if admin is None:
            raise Unauthorized

        history: list[tuple[str, str]] = []
        if conversation_id is None:
            conversation = Conversation(business_id=auth.business_id)
            session.add(conversation)
            session.flush()
            conversation_id = conversation.id
        else:
            found = session.scalar(
                select(Conversation.id).where(
                    Conversation.id == conversation_id, Conversation.business_id == auth.business_id
                )
            )
            if found is None:
                raise ConversationNotFound
            recent = session.execute(
                select(Message.role, Message.content)
                .where(Message.conversation_id == conversation_id, Message.business_id == auth.business_id)
                .order_by(Message.created_at.desc(), Message.id)
                .limit(HISTORY_MESSAGES)
            ).all()
            history = [(row.role, row.content) for row in reversed(recent)]

        session.add(
            Message(
                business_id=auth.business_id,
                conversation_id=conversation_id,
                role="visitor",
                content=question,
            )
        )
    return Turn(auth.business_id, conversation_id, question, history)


def _finish_turn(turn: Turn, answer: str, answered: bool, product_not_found: bool = False) -> uuid.UUID:
    with db.business_scope(turn.business_id) as session:
        message = Message(
            business_id=turn.business_id,
            conversation_id=turn.conversation_id,
            role="bot",
            content=answer,
        )
        session.add(message)
        session.flush()
        if not answered:
            session.add(
                UnansweredQuestion(
                    business_id=turn.business_id,
                    conversation_id=turn.conversation_id,
                    question=turn.question,
                    reason="not_in_knowledge",
                )
            )
        elif product_not_found:
            # The Visitor got a real answer ("we do not sell that"). The question is kept anyway:
            # it tells the Admin which Product people look for that the shop does not carry.
            session.add(
                UnansweredQuestion(
                    business_id=turn.business_id,
                    conversation_id=turn.conversation_id,
                    question=turn.question,
                    reason="product_not_found",
                )
            )
        return message.id


def _record_model_error(turn: Turn) -> None:
    """Keep a trace of a question that got no answer because the provider failed, so the
    Admin still sees it. Never raises: this runs while handling another error."""
    try:
        with db.business_scope(turn.business_id) as session:
            session.add(
                UnansweredQuestion(
                    business_id=turn.business_id,
                    conversation_id=turn.conversation_id,
                    question=turn.question,
                    reason="model_error",
                )
            )
    except Exception:
        logger.exception("could not record the failed turn")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


class ThinkFilter:
    """Drops <think>...</think> blocks from a token stream, even when a tag is split
    across chunks. Some reasoning models emit them inline; they must not reach Visitors."""

    OPEN, CLOSE = "<think>", "</think>"

    def __init__(self) -> None:
        self._buffer = ""
        self._inside = False

    def feed(self, text: str) -> str:
        self._buffer += text
        visible = ""
        while True:
            tag = self.CLOSE if self._inside else self.OPEN
            index = self._buffer.find(tag)
            if index != -1:
                if not self._inside:
                    visible += self._buffer[:index]
                self._buffer = self._buffer[index + len(tag) :]
                self._inside = not self._inside
                continue
            # Keep a possible partial tag at the end of the buffer for the next chunk.
            keep = 0
            for size in range(min(len(tag) - 1, len(self._buffer)), 0, -1):
                if tag.startswith(self._buffer[-size:]):
                    keep = size
                    break
            if not self._inside:
                visible += self._buffer[: len(self._buffer) - keep]
            self._buffer = self._buffer[len(self._buffer) - keep :]
            return visible

    def flush(self) -> str:
        rest, self._buffer = ("" if self._inside else self._buffer), ""
        return rest


def stream_turn(turn: Turn) -> Iterator[str]:
    """Yield Server-Sent Events for one chat turn."""
    yield _sse("meta", {"conversation_id": str(turn.conversation_id)})
    state = {
        "business_id": turn.business_id,
        "question": turn.question,
        "history": turn.history,
    }
    think_filter = ThinkFilter()
    final: dict = {}
    try:
        for mode, payload in conversation_graph.stream(state, stream_mode=["messages", "values"]):
            if mode == "messages":
                chunk, metadata = payload
                if metadata.get("langgraph_node") == "answer" and chunk.content:
                    visible = think_filter.feed(str(chunk.content))
                    if visible:
                        yield _sse("token", {"text": visible})
            else:
                final = payload
        tail = think_filter.flush()
        if tail:
            yield _sse("token", {"text": tail})
        answered = bool(final.get("answerable"))
        if not answered:
            # The decline message is static text produced without an LLM stream, so send it whole.
            yield _sse("token", {"text": final["answer"]})
        message_id = _finish_turn(turn, final["answer"], answered, bool(final.get("product_not_found")))
    except ModelError as exc:
        logger.warning("Conversation turn failed at the model provider: %s", exc)
        _record_model_error(turn)
        yield _sse("error", {"detail": "Layanan AI sedang bermasalah, coba lagi sebentar lagi"})
        return
    except Exception:
        logger.exception("chat turn failed")
        yield _sse("error", {"detail": "Terjadi kesalahan, coba lagi"})
        return
    yield _sse("done", {"message_id": str(message_id), "answered": answered})
