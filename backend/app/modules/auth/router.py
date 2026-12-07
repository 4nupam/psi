"""FastAPI router for organization registration, login, logout, and profile."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_db_session
from app.core.deps import ACCESS_COOKIE_NAME, AuthenticatedAdmin, get_current_admin
from app.modules.auth.schemas import AuthResponse, LoginRequest, MeResponse, RegisterRequest
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _set_auth_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.environment == "production",
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthResponse:
    """Register a new organization and primary administrator account."""
    auth_response = await AuthService(session).register(payload)
    _set_auth_cookie(response, auth_response.access_token)
    return auth_response


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AuthResponse:
    """Authenticate an organization administrator."""
    auth_response = await AuthService(session).login(payload)
    _set_auth_cookie(response, auth_response.access_token)
    return auth_response


@router.post("/logout")
async def logout(response: Response) -> dict[str, str]:
    """Clear the administrative session cookie."""
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=MeResponse)
async def me(
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
) -> MeResponse:
    """Return the currently authenticated user and organization."""
    return AuthService.build_me_response(admin)
