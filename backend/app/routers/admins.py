import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import get_auth_context, get_business_db, get_current_admin
from app.models import Admin
from app.schemas import AdminOut
from app.security import AuthContext

# Every endpoint here depends on get_current_admin, so anonymous callers are rejected.
router = APIRouter(
    prefix="/admins", tags=["admins"], dependencies=[Depends(get_current_admin)]
)


@router.get("", response_model=list[AdminOut])
def list_admins(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> list[Admin]:
    """Admins of the caller's Business. The business_id filter lives in the query
    (first layer) and RLS is the second safety net (ADR 0001)."""
    return list(
        session.scalars(
            select(Admin)
            .where(Admin.business_id == auth.business_id)
            .order_by(Admin.created_at)
        )
    )


@router.get("/{admin_id}", response_model=AdminOut)
def get_admin(
    admin_id: uuid.UUID,
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> Admin:
    admin = session.scalar(
        select(Admin).where(
            Admin.id == admin_id, Admin.business_id == auth.business_id
        )
    )
    if admin is None:
        # An Admin of another Business looks identical to a nonexistent Admin.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Admin tidak ditemukan")
    return admin
