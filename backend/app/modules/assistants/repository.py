"""Tenant-scoped data access repository for assistants and public token lookup."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.db import bind_tenant_rls
from app.db.models import Assistant


class AssistantRepository:
    """Encapsulates assistant queries with strict organization isolation."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        organization_id: UUID,
        name: str,
        description: str | None,
        token_hash: str,
        token_encrypted: str,
        token_prefix: str,
        settings: dict[str, Any],
    ) -> Assistant:
        await bind_tenant_rls(self.session, organization_id)
        assistant = Assistant(
            organization_id=organization_id,
            name=name,
            description=description,
            token_hash=token_hash,
            token_encrypted=token_encrypted,
            token_prefix=token_prefix,
            is_active=True,
            settings=settings,
        )
        self.session.add(assistant)
        await self.session.flush()
        return assistant

    async def list_for_org(self, organization_id: UUID) -> list[Assistant]:
        await bind_tenant_rls(self.session, organization_id)
        stmt = (
            select(Assistant)
            .where(Assistant.organization_id == organization_id)
            .order_by(Assistant.created_at.desc())
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_for_org(
        self, assistant_id: UUID, organization_id: UUID
    ) -> Assistant | None:
        await bind_tenant_rls(self.session, organization_id)
        stmt = select(Assistant).where(
            Assistant.id == assistant_id,
            Assistant.organization_id == organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def rotate_token(
        self,
        assistant: Assistant,
        *,
        token_hash: str,
        token_encrypted: str,
        token_prefix: str,
    ) -> Assistant:
        assistant.token_hash = token_hash
        assistant.token_encrypted = token_encrypted
        assistant.token_prefix = token_prefix
        assistant.token_rotated_at = datetime.now(UTC)
        await self.session.flush()
        return assistant

    async def get_active_by_token_hash(self, token_hash: str) -> Assistant | None:
        """Resolve public assistant by SHA-256 token hash and bind tenant RLS."""
        stmt = (
            select(Assistant)
            .options(joinedload(Assistant.organization))
            .where(Assistant.token_hash == token_hash, Assistant.is_active.is_(True))
        )
        assistant = (await self.session.execute(stmt)).scalar_one_or_none()
        if assistant is not None:
            await bind_tenant_rls(self.session, assistant.organization_id)
        return assistant
