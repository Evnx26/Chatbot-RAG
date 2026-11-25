import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.deps import get_auth_context
from app.rag.conversation import ConversationNotFound, Unauthorized, prepare_turn, stream_turn
from app.schemas import MessageRequest
from app.security import AuthContext

router = APIRouter(tags=["conversations"])


@router.post("/conversations/messages")
def post_message(
    body: MessageRequest, auth: Annotated[AuthContext, Depends(get_auth_context)]
) -> StreamingResponse:
    """Stream one chatbot answer as Server-Sent Events (meta, token..., done | error).

    In Phase 1 only a logged-in Admin can chat (to try the bot and run the eval).
    The public, Visitor-facing endpoint arrives with the widget in Phase 3.
    No DB session is injected here: the turn opens short scopes of its own so no
    connection is held while the answer streams.
    """
    try:
        turn = prepare_turn(auth, body.message, body.conversation_id)
    except Unauthorized:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesi tidak valid") from None
    except ConversationNotFound:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Percakapan tidak ditemukan") from None
    return StreamingResponse(
        stream_turn(turn),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
