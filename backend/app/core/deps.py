"""FastAPI dependencies for admin authentication and tenant RLS binding."""

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.db import bind_tenant_rls, get_db_session
from app.core.exceptions import AppError
from app.core.logging import organization_id_ctx
from app.core.security import decode_access_token
from app.db.models import User

ACCESS_COOKIE_NAME = "psi_access_token"


@dataclass(frozen=True)
class AuthenticatedAdmin:
    """Verified administrative user and owning tenant organization."""

    user_id: UUID
    organization_id: UUID
    email: str
    full_name: str
    role: str
    organization_name: str
    organization_slug: str
    max_documents: int


def _extract_bearer_or_cookie(
    authorization: str | None,
    cookie_token: str | None,
) -> str:
    if authorization:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise AppError(
                code="INVALID_AUTH_HEADER",
                message="Authorization header must use Bearer token format.",
                status_code=401,
            )
        raw = token.strip()
        if raw.startswith("ast_"):
            raise AppError(
                code="ASSISTANT_TOKEN_FORBIDDEN",
                message="Assistant tokens cannot access administrative endpoints.",
                status_code=403,
            )
        return raw

    if cookie_token:
        return cookie_token

    raise AppError(
        code="AUTHENTICATION_REQUIRED",
        message="Authentication credentials were not provided.",
        status_code=401,
    )


async def get_current_admin(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    authorization: Annotated[str | None, Header()] = None,
    psi_access_token: Annotated[str | None, Cookie(alias=ACCESS_COOKIE_NAME)] = None,
) -> AuthenticatedAdmin:
    """Authenticate an organization admin via JWT and bind PostgreSQL tenant RLS."""
    raw_token = _extract_bearer_or_cookie(authorization, psi_access_token)
    payload = decode_access_token(raw_token)

    try:
        user_id = UUID(str(payload["sub"]))
        token_org_id = UUID(str(payload["org_id"]))
    except (KeyError, ValueError) as exc:
        raise AppError(
            code="INVALID_TOKEN",
            message="Authentication token claims are malformed.",
            status_code=401,
        ) from exc

    stmt = (
        select(User)
        .options(joinedload(User.organization))
        .where(User.id == user_id, User.organization_id == token_org_id)
    )
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None:
        raise AppError(
            code="AUTHENTICATION_FAILED",
            message="User account not found for provided credentials.",
            status_code=401,
        )

    if not user.is_active:
        raise AppError(
            code="ACCOUNT_DISABLED",
            message="This user account has been deactivated.",
            status_code=403,
        )

    # Bind correlation context and transaction-local PostgreSQL RLS
    organization_id_ctx.set(str(user.organization_id))
    await bind_tenant_rls(session, user.organization_id)

    return AuthenticatedAdmin(
        user_id=user.id,
        organization_id=user.organization_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        organization_name=user.organization.name,
        organization_slug=user.organization.slug,
        max_documents=user.organization.max_documents,
    )
