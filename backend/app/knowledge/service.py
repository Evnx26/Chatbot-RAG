import uuid

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy.orm import Session

from app.ai import models
from app.knowledge.extract import extract_text
from app.models import Knowledge, KnowledgeChunk

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=CHUNK_SIZE,
    chunk_overlap=CHUNK_OVERLAP,
    separators=["\n\n", "\n", ". ", " ", ""],
)


def ingest_knowledge(
    session: Session,
    business_id: uuid.UUID,
    filename: str,
    content_type: str,
    data: bytes,
) -> Knowledge:
    """Extract, chunk and embed a file, then store it for `business_id`.

    Nothing is written if any step fails: the caller's transaction is not committed.
    Raises UnsupportedFile / UnreadableFile / models.ModelError.
    """
    chunks = _splitter.split_text(extract_text(filename, data))
    vectors = models.embed_documents(chunks)

    knowledge = Knowledge(
        business_id=business_id,
        filename=filename,
        content_type=content_type,
        byte_size=len(data),
        chunk_count=len(chunks),
    )
    session.add(knowledge)
    session.flush()
    session.add_all(
        KnowledgeChunk(
            business_id=business_id,
            knowledge_id=knowledge.id,
            position=position,
            content=content,
            embedding=vector,
        )
        for position, (content, vector) in enumerate(zip(chunks, vectors, strict=True))
    )
    session.flush()
    return knowledge
