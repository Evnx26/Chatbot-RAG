from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import get_auth_context, get_business_db, get_current_admin
from app.models import UnansweredQuestion
from app.schemas import UnansweredQuestionOut
from app.security import AuthContext

# Every endpoint here depends on get_current_admin, so anonymous callers are rejected.
router = APIRouter(
    prefix="/unanswered-questions",
    tags=["unanswered-questions"],
    dependencies=[Depends(get_current_admin)],
)


@router.get("", response_model=list[UnansweredQuestionOut])
def list_unanswered_questions(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> list[UnansweredQuestion]:
    return list(
        session.scalars(
            select(UnansweredQuestion)
            .where(UnansweredQuestion.business_id == auth.business_id)
            .order_by(UnansweredQuestion.created_at.desc())
        )
    )
