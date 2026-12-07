"""FastAPI routers for organization dashboard overview and usage analytics."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db_session
from app.core.deps import AuthenticatedAdmin, get_current_admin
from app.modules.usage.repository import UsageRepository
from app.modules.usage.schemas import DashboardResponse, UsageSummaryResponse

router = APIRouter(prefix="/api/v1", tags=["Dashboard & Usage"])


@router.get("/dashboard", response_model=DashboardResponse)
async def get_dashboard(
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DashboardResponse:
    """Return organization-level knowledge base, assistant, and usage summary."""
    return await UsageRepository(session).get_dashboard(
        organization_id=admin.organization_id,
        organization_name=admin.organization_name,
        organization_slug=admin.organization_slug,
        max_documents=admin.max_documents,
    )


@router.get("/usage", response_model=UsageSummaryResponse)
async def get_usage(
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> UsageSummaryResponse:
    """Return organization-scoped assistant query telemetry and totals."""
    return await UsageRepository(session).get_usage_summary(
        admin.organization_id, recent_limit=limit
    )
