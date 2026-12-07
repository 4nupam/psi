"""Tenant-scoped usage logging and dashboard aggregation repository."""

from uuid import UUID

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import bind_tenant_rls
from app.db.models import Assistant, Document, UsageLog
from app.modules.usage.schemas import DashboardResponse, UsageLogEntry, UsageSummaryResponse


class UsageRepository:
    """Encapsulates tenant-scoped usage persistence and analytics queries."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record_usage(
        self,
        *,
        organization_id: UUID,
        assistant_id: UUID,
        question_type: str,
        answer_status: str,
        needs_human_review: bool,
        decision_count: int,
        prompt_tokens: int,
        completion_tokens: int,
        latency_ms: int,
    ) -> UsageLog:
        await bind_tenant_rls(self.session, organization_id)
        entry = UsageLog(
            organization_id=organization_id,
            assistant_id=assistant_id,
            question_type=question_type,
            answer_status=answer_status,
            needs_human_review=needs_human_review,
            decision_count=decision_count,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def get_usage_summary(
        self, organization_id: UUID, *, recent_limit: int = 20
    ) -> UsageSummaryResponse:
        await bind_tenant_rls(self.session, organization_id)
        agg_stmt = select(
            func.count(UsageLog.id).label("total_asked"),
            func.coalesce(
                func.sum(case((UsageLog.answer_status == "answered", 1), else_=0)), 0
            ).label("answered"),
            func.coalesce(
                func.sum(
                    case(
                        (UsageLog.answer_status == "insufficient_information", 1),
                        else_=0,
                    )
                ),
                0,
            ).label("insufficient_information"),
            func.coalesce(
                func.sum(case((UsageLog.needs_human_review.is_(True), 1), else_=0)), 0
            ).label("needs_human_review"),
            func.coalesce(
                func.sum(case((UsageLog.answer_status == "error", 1), else_=0)), 0
            ).label("error"),
            func.coalesce(func.avg(UsageLog.latency_ms), 0.0).label("avg_latency_ms"),
        ).where(UsageLog.organization_id == organization_id)

        agg = (await self.session.execute(agg_stmt)).one()

        recent_stmt = (
            select(UsageLog, Assistant.name.label("assistant_name"))
            .outerjoin(
                Assistant,
                and_(
                    Assistant.id == UsageLog.assistant_id,
                    Assistant.organization_id == UsageLog.organization_id,
                ),
            )
            .where(UsageLog.organization_id == organization_id)
            .order_by(UsageLog.created_at.desc())
            .limit(recent_limit)
        )
        recent_rows = (await self.session.execute(recent_stmt)).all()

        return UsageSummaryResponse(
            total_asked=int(agg.total_asked or 0),
            answered=int(agg.answered or 0),
            insufficient_information=int(agg.insufficient_information or 0),
            needs_human_review=int(agg.needs_human_review or 0),
            error=int(agg.error or 0),
            avg_latency_ms=round(float(agg.avg_latency_ms or 0.0), 1),
            recent_logs=[
                UsageLogEntry(
                    id=row.UsageLog.id,
                    assistant_id=row.UsageLog.assistant_id,
                    assistant_name=row.assistant_name or "Unknown Assistant",
                    question_type=row.UsageLog.question_type,
                    answer_status=row.UsageLog.answer_status,
                    needs_human_review=row.UsageLog.needs_human_review,
                    decision_count=row.UsageLog.decision_count,
                    latency_ms=row.UsageLog.latency_ms,
                    created_at=row.UsageLog.created_at,
                )
                for row in recent_rows
            ],
        )

    async def get_dashboard(
        self,
        *,
        organization_id: UUID,
        organization_name: str,
        organization_slug: str,
        max_documents: int,
    ) -> DashboardResponse:
        await bind_tenant_rls(self.session, organization_id)
        doc_stmt = select(
            func.count(Document.id).label("total"),
            func.coalesce(
                func.sum(case((Document.status == "indexed", 1), else_=0)), 0
            ).label("indexed"),
            func.coalesce(
                func.sum(
                    case(
                        (Document.status.in_(["uploaded", "queued", "processing"]), 1),
                        else_=0,
                    )
                ),
                0,
            ).label("processing"),
            func.coalesce(
                func.sum(case((Document.status == "failed", 1), else_=0)), 0
            ).label("failed"),
        ).where(
            Document.organization_id == organization_id,
            Document.status != "deleting",
        )
        doc_agg = (await self.session.execute(doc_stmt)).one()

        ast_count = int(
            (
                await self.session.execute(
                    select(func.count(Assistant.id)).where(
                        Assistant.organization_id == organization_id,
                        Assistant.is_active.is_(True),
                    )
                )
            ).scalar_one()
        )
        usage = await self.get_usage_summary(organization_id, recent_limit=10)
        return DashboardResponse(
            organization_id=organization_id,
            organization_name=organization_name,
            organization_slug=organization_slug,
            documents_total=int(doc_agg.total or 0),
            documents_indexed=int(doc_agg.indexed or 0),
            documents_processing=int(doc_agg.processing or 0),
            documents_failed=int(doc_agg.failed or 0),
            max_documents=max_documents,
            assistants_count=ast_count,
            usage=usage,
        )
