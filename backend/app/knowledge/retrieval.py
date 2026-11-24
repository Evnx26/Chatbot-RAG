import uuid
from dataclasses import dataclass

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models import Knowledge, KnowledgeChunk


@dataclass(frozen=True)
class RetrievedChunk:
    content: str
    filename: str
    distance: float  # cosine distance: 0 = identical, 2 = opposite


def retrieve_chunks(
    session: Session, business_id: uuid.UUID, query_vector: list[float], k: int = 4
) -> list[RetrievedChunk]:
    """Nearest chunks of Knowledge owned by `business_id`.

    The business_id filter is explicit (ADR 0001); RLS is the second safety net.
    """
    distance = KnowledgeChunk.embedding.cosine_distance(query_vector).label("distance")
    rows = session.execute(
        select(KnowledgeChunk.content, Knowledge.filename, distance)
        .join(
            Knowledge,
            and_(
                Knowledge.id == KnowledgeChunk.knowledge_id,
                Knowledge.business_id == KnowledgeChunk.business_id,
            ),
        )
        .where(KnowledgeChunk.business_id == business_id)
        .order_by(distance)
        .limit(k)
    ).all()
    return [RetrievedChunk(content=r.content, filename=r.filename, distance=r.distance) for r in rows]
