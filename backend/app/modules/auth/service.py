"""Business logic for organization registration, login, and session retrieval."""

import re
import secrets

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import AuthenticatedAdmin
from app.core.exceptions import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import (
    AuthResponse,
    LoginRequest,
    MeResponse,
    OrganizationSummary,
    RegisterRequest,
    UserSummary,
)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "organization"


class AuthService:
    """Coordinates organization onboarding and JWT session issuance."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AuthRepository(session)
        self.settings = get_settings()

    async def _unique_slug(self, name: str) -> str:
        base = _slugify(name)[:160]
        if not await self.repo.slug_exists(base):
            return base
        for _ in range(5):
            candidate = f"{base[:150]}-{secrets.token_hex(3)}"
            if not await self.repo.slug_exists(candidate):
                return candidate
        return f"{base[:140]}-{secrets.token_hex(6)}"

    async def register(self, payload: RegisterRequest) -> AuthResponse:
        """Create a new organization and its admin user atomically."""
        existing = await self.repo.get_user_by_email(payload.email)
        if existing is not None:
            raise AppError(
                code="EMAIL_ALREADY_EXISTS",
                message="An account with this email address already exists.",
                status_code=409,
            )

        slug = await self._unique_slug(payload.organization_name)
        password_hash = hash_password(payload.password)

        org, user = await self.repo.create_organization_and_admin(
            organization_name=payload.organization_name,
            slug=slug,
            full_name=payload.full_name,
            email=payload.email,
            password_hash=password_hash,
            max_documents=self.settings.max_docs_per_org,
        )
        await self.session.commit()

        token = create_access_token(
            user_id=user.id,
            organization_id=org.id,
            role=user.role,
        )
        return AuthResponse(
            access_token=token,
            user=UserSummary(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
            ),
            organization=OrganizationSummary(
                id=org.id,
                name=org.name,
                slug=org.slug,
                max_documents=org.max_documents,
            ),
        )

    async def login(self, payload: LoginRequest) -> AuthResponse:
        """Validate email/password credentials and return JWT + profile."""
        user = await self.repo.get_user_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise AppError(
                code="INVALID_CREDENTIALS",
                message="Invalid email or password.",
                status_code=401,
            )

        if not user.is_active:
            raise AppError(
                code="ACCOUNT_DISABLED",
                message="This user account has been deactivated.",
                status_code=403,
            )

        org = user.organization
        token = create_access_token(
            user_id=user.id,
            organization_id=org.id,
            role=user.role,
        )
        return AuthResponse(
            access_token=token,
            user=UserSummary(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
            ),
            organization=OrganizationSummary(
                id=org.id,
                name=org.name,
                slug=org.slug,
                max_documents=org.max_documents,
            ),
        )

    @staticmethod
    def build_me_response(admin: AuthenticatedAdmin) -> MeResponse:
        """Convert authenticated admin dependency into API response schema."""
        return MeResponse(
            user=UserSummary(
                id=admin.user_id,
                email=admin.email,
                full_name=admin.full_name,
                role=admin.role,
            ),
            organization=OrganizationSummary(
                id=admin.organization_id,
                name=admin.organization_name,
                slug=admin.organization_slug,
                max_documents=admin.max_documents,
            ),
        )
