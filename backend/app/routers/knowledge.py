import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.models import ModelError
from app.deps import get_auth_context, get_business_db, get_current_admin
from app.knowledge.extract import SUPPORTED_EXTENSIONS, UnreadableFile, UnsupportedFile
from app.knowledge.service import ingest_knowledge
from app.models import Knowledge
from app.schemas import KnowledgeOut
from app.security import AuthContext

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

# Every endpoint here depends on get_current_admin, so anonymous callers are rejected.
router = APIRouter(
    prefix="/knowledge", tags=["knowledge"], dependencies=[Depends(get_current_admin)]
)


@router.post("", response_model=KnowledgeOut, status_code=status.HTTP_201_CREATED)
def upload_knowledge(
    file: Annotated[UploadFile, File()],
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> Knowledge:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"File terlalu besar (maksimal {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)",
        )
    try:
        knowledge = ingest_knowledge(
            session,
            auth.business_id,
            file.filename or "knowledge",
            file.content_type or "application/octet-stream",
            data,
        )
    except UnsupportedFile:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Format file tidak didukung. Gunakan " + ", ".join(sorted(SUPPORTED_EXTENSIONS)),
        ) from None
    except UnreadableFile:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "File tidak bisa dibaca atau tidak berisi teks. PDF hasil scan (berupa gambar) belum didukung.",
        ) from None
    except ModelError as exc:
        logger.warning("Knowledge upload failed at the model provider: %s", exc)
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Layanan AI sedang bermasalah, coba lagi sebentar lagi"
        ) from None
    session.commit()
    return knowledge


@router.get("", response_model=list[KnowledgeOut])
def list_knowledge(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> list[Knowledge]:
    return list(
        session.scalars(
            select(Knowledge)
            .where(Knowledge.business_id == auth.business_id)
            .order_by(Knowledge.created_at.desc())
        )
    )


@router.delete("/{knowledge_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_knowledge(
    knowledge_id: uuid.UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> None:
    knowledge = session.scalar(
        select(Knowledge).where(
            Knowledge.id == knowledge_id, Knowledge.business_id == auth.business_id
        )
    )
    if knowledge is None:
        # Knowledge of another Business looks identical to nonexistent Knowledge.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Knowledge tidak ditemukan")
    session.delete(knowledge)
    session.commit()
