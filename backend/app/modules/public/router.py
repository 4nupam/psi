"""Public unauthenticated visitor endpoints with token validation and rate limiting."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db_session
from app.core.exceptions import AppError
from app.core.logging import organization_id_ctx
from app.core.rate_limit import public_ask_rate_limiter
from app.modules.ai.orchestrator import AIOrchestrator
from app.modules.ai.schemas import (
    PublicAskEnvelopeRequest,
    PublicAskRequest,
    PublicAskResponse,
)
from app.modules.assistants.schemas import PublicAssistantMetadataResponse
from app.modules.assistants.service import AssistantService

router = APIRouter(tags=["Public Assistant"])


async def _enforce_rate_limit(request: Request, token: str) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key = f"ask:{client_ip}:{token[:16]}"
    allowed, retry_after = await public_ask_rate_limiter.check(key)
    if not allowed:
        raise AppError(
            code="RATE_LIMIT_EXCEEDED",
            message="Too many questions sent in a short period. Please wait before retrying.",
            status_code=429,
            details={"retry_after_seconds": retry_after},
        )


@router.get(
    "/api/v1/public/assistants/{token}",
    response_model=PublicAssistantMetadataResponse,
)
async def get_public_assistant_metadata(
    token: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicAssistantMetadataResponse:
    """Validate an assistant token and return public chat UI metadata."""
    service = AssistantService(session)
    assistant = await service.resolve_public_assistant(token)
    organization_id_ctx.set(str(assistant.organization_id))
    return service.to_public_metadata(assistant)


@router.post(
    "/api/v1/public/assistants/{token}/ask",
    response_model=PublicAskResponse,
)
async def ask_public_assistant(
    token: str,
    payload: PublicAskRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicAskResponse:
    """Answer a visitor's natural-language question using tenant RAG + Gemini + System 1."""
    await _enforce_rate_limit(request, token)
    service = AssistantService(session)
    assistant = await service.resolve_public_assistant(token)
    organization_id_ctx.set(str(assistant.organization_id))
    return await AIOrchestrator(session).answer_question(
        assistant=assistant,
        question=payload.question,
        visitor_session_id=payload.visitor_session_id,
    )


@router.post("/api/ask", response_model=PublicAskResponse)
async def ask_convenience_endpoint(
    payload: PublicAskEnvelopeRequest,
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicAskResponse:
    """Convenience endpoint matching conceptual POST /api/ask {token, question}."""
    await _enforce_rate_limit(request, payload.token)
    service = AssistantService(session)
    assistant = await service.resolve_public_assistant(payload.token)
    organization_id_ctx.set(str(assistant.organization_id))
    return await AIOrchestrator(session).answer_question(
        assistant=assistant,
        question=payload.question,
        visitor_session_id=payload.visitor_session_id,
    )
