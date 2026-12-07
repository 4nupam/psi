"""Data access repository for organization and user authentication."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.db.models import Organization, User


class AuthRepository:
    """Encapsulates SQL queries for organizations and user credentials."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_by_email(self, email: str) -> User | None:
        stmt = (
            select(User)
            .options(joinedload(User.organization))
            .where(User.email == email.lower())
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def slug_exists(self, slug: str) -> bool:
        stmt = select(Organization.id).where(Organization.slug == slug)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def create_organization_and_admin(
        self,
        *,
        organization_name: str,
        slug: str,
        full_name: str,
        email: str,
        password_hash: str,
        max_documents: int,
    ) -> tuple[Organization, User]:
        org = Organization(
            name=organization_name,
            slug=slug,
            max_documents=max_documents,
        )
        self.session.add(org)
        await self.session.flush()

        user = User(
            organization_id=org.id,
            email=email.lower(),
            full_name=full_name,
            password_hash=password_hash,
            role="admin",
            is_active=True,
        )
        self.session.add(user)
        await self.session.flush()
        return org, user
