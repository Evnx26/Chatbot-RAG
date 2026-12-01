"""The public storefront: read-only, no login, one Business per slug.

There is no JWT here, so the Business context comes from the slug in the URL via the narrow
SECURITY DEFINER lookup in migration 0003. Everything after that reads through a normal
Business-scoped session, so RLS and the explicit business_id filters still apply.
Only active Products are listed, and only Visitor-safe fields: stock is a label, never a number.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import db
from app.catalog import service
from app.catalog.schemas import PublicBusinessOut, PublicProductOut

router = APIRouter(prefix="/public/businesses", tags=["public"])

AnonSession = Annotated[Session, Depends(db.anonymous_session)]


def _find_business(session: Session, slug: str) -> tuple[uuid.UUID, str]:
    row = session.execute(text("SELECT id, name FROM public_find_business_by_slug(:slug)"), {"slug": slug}).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Business tidak ditemukan")
    return row.id, row.name


@router.get("/{slug}", response_model=PublicBusinessOut)
def get_business(slug: str, session: AnonSession) -> PublicBusinessOut:
    _, name = _find_business(session, slug)
    return PublicBusinessOut(name=name, slug=slug)


@router.get("/{slug}/products", response_model=list[PublicProductOut])
def list_products(
    slug: str,
    session: AnonSession,
    category: Annotated[Literal["baju", "celana", "rok", "aksesoris"] | None, Query()] = None,
    gender: Annotated[Literal["pria", "wanita", "unisex"] | None, Query()] = None,
) -> list[PublicProductOut]:
    business_id, _ = _find_business(session, slug)
    with db.business_scope(business_id) as scoped:
        items = service.list_products(scoped, business_id, only_active=True, category=category, gender=gender)
    return [service.to_public(item) for item in items]
