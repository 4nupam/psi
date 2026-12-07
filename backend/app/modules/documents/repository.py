"""Tenant-scoped data access repository for PDF documents."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Document, Organization


class DocumentRepository:
    """Enforces organization-scoped queries for document lifecycle operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def lock_organization(self, organization_id: UUID) -> Organization | None:
        """Acquire a row lock on the organization to prevent concurrent quota races."""
        stmt = (
            select(Organization)
            .where(Organization.id == organization_id)
            .with_for_update()
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def count_active_for_org(self, organization_id: UUID) -> int:
        stmt = select(func.count(Document.id)).where(
            Document.organization_id == organization_id,
            Document.status != "deleting",
        )
        return int((await self.session.execute(stmt)).scalar_one())

    async def exists_by_sha256(self, organization_id: UUID, content_sha256: str) -> bool:
        stmt = select(Document.id).where(
            Document.organization_id == organization_id,
            Document.content_sha256 == content_sha256,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none() is not None

    async def get_by_id_for_org(
        self, document_id: UUID, organization_id: UUID
    ) -> Document | None:
        stmt = select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_org(
        self, organization_id: UUID, *, page: int, page_size: int
    ) -> tuple[list[Document], int]:
        count_stmt = select(func.count(Document.id)).where(
            Document.organization_id == organization_id,
            Document.status != "deleting",
        )
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(Document)
            .where(
                Document.organization_id == organization_id,
                Document.status != "deleting",
            )
            .order_by(Document.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await self.session.execute(stmt)).scalars().all())
        return items, total

    async def delete_for_org(self, document: Document) -> None:
        await self.session.delete(document)
        await self.session.flush()
