import re
import secrets
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import db
from app.deps import get_business_db, get_current_admin
from app.models import Admin, Business
from app.schemas import LoginRequest, MeResponse, SignupRequest, TokenResponse
from app.security import AuthContext, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

AnonSession = Annotated[Session, Depends(db.anonymous_session)]


EMAIL_CONSTRAINT = "uq_admin_email_lower"
SLUG_CONSTRAINT = "uq_business_slug"
SLUG_ATTEMPTS = 3


def _violated_constraint(exc: IntegrityError) -> str | None:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "business"
    return f"{base[:40]}-{secrets.token_hex(3)}"


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(body: SignupRequest, session: AnonSession) -> TokenResponse:
    """Create a new Business together with its first Admin in one transaction."""
    business_id = uuid.uuid4()
    admin_id = uuid.uuid4()
    password_hash = hash_password(body.password)
    for _ in range(SLUG_ATTEMPTS):
        try:
            # Set the context to the Business about to be created first, so the
            # WITH CHECK policy lets the Business and Admin inserts through.
            db.set_business_context(session, business_id)
            session.add(
                Business(id=business_id, name=body.business_name, slug=_slugify(body.business_name))
            )
            session.flush()
            session.add(
                Admin(
                    id=admin_id,
                    business_id=business_id,
                    email=body.email.lower(),
                    password_hash=password_hash,
                    full_name=body.full_name,
                )
            )
            session.commit()
            return TokenResponse(
                access_token=create_access_token(AuthContext(admin_id, business_id))
            )
        except IntegrityError as exc:
            session.rollback()
            constraint = _violated_constraint(exc)
            if constraint == EMAIL_CONSTRAINT:
                raise HTTPException(status.HTTP_409_CONFLICT, "Email sudah terdaftar") from None
            if constraint != SLUG_CONSTRAINT:
                raise
            # Slug collision: retry with a new slug (different random suffix).
    raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Pendaftaran gagal, coba lagi")


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, session: AnonSession) -> TokenResponse:
    row = session.execute(
        text("SELECT * FROM auth_find_admin_by_email(:email)"), {"email": body.email}
    ).first()
    # Always verify a hash (a dummy one if the email is unknown) to keep response time equal.
    if not verify_password(body.password, row.password_hash if row else None) or row is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email atau password salah")
    return TokenResponse(
        access_token=create_access_token(AuthContext(row.id, row.business_id))
    )


@router.get("/me", response_model=MeResponse)
def me(
    admin: Annotated[Admin, Depends(get_current_admin)],
    session: Annotated[Session, Depends(get_business_db)],
) -> MeResponse:
    business = session.get(Business, admin.business_id)
    return MeResponse(admin=admin, business=business)
