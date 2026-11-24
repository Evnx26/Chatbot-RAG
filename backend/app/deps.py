import uuid
from collections.abc import Iterator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import db
from app.models import Admin
from app.security import AuthContext, Role, decode_access_token

_bearer = HTTPBearer(auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Sesi tidak valid",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_auth_context(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthContext:
    """business_id only ever comes from the server-signed token, never from
    the request body, query, or path."""
    if credentials is None:
        raise _unauthorized()
    try:
        claims = decode_access_token(credentials.credentials)
        if claims["role"] != Role.ADMIN:
            raise _unauthorized()
        return AuthContext(uuid.UUID(claims["sub"]), uuid.UUID(claims["business_id"]))
    except (jwt.PyJWTError, ValueError):
        raise _unauthorized() from None


def get_business_db(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
) -> Iterator[Session]:
    """DB session with the Business context taken from the token. Endpoints
    that write data must call session.commit() themselves.

    This context activates RLS (the second safety net). Every query must still
    filter on business_id itself (ADR 0001)."""
    yield from db.business_session(auth.business_id)


def get_current_admin(
    auth: Annotated[AuthContext, Depends(get_auth_context)],
    session: Annotated[Session, Depends(get_business_db)],
) -> Admin:
    """A valid token is not enough: the Admin must actually exist in the
    Business named in the token. A deleted Admin is rejected automatically."""
    admin = session.scalar(
        select(Admin).where(
            Admin.id == auth.admin_id, Admin.business_id == auth.business_id
        )
    )
    if admin is None:
        raise _unauthorized()
    return admin
