"""Public unauthenticated visitor endpoints with token validation and rate limiting."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db_session
from app.core.exceptions import AppError
from app.core.logging import organization_id_ctx
from app.core.rate_limit import public_ask_rate_limiter
from app.db.models import Conversation, Message
from app.modules.ai.orchestrator import AIOrchestrator
from app.modules.ai.schemas import (
    PublicAskEnvelopeRequest,
    PublicAskRequest,
    PublicAskResponse,
    PublicChatHistoryResponse,
    PublicMessageItem,
)
from app.modules.assistants.schemas import PublicAssistantMetadataResponse
from app.modules.assistants.service import AssistantService
from app.modules.decision_engine.schemas import AggregatedDecisionOutcome, CitationRef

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


@router.get(
    "/api/v1/public/assistants/{token}/history",
    response_model=PublicChatHistoryResponse,
)
async def get_public_chat_history(
    token: str,
    visitor_session_id: Annotated[str, Query(min_length=4, max_length=128)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicChatHistoryResponse:
    """Restore persisted conversation turns for a visitor session."""
    service = AssistantService(session)
    assistant = await service.resolve_public_assistant(token)
    organization_id_ctx.set(str(assistant.organization_id))

    conv = (
        await session.execute(
            select(Conversation).where(
                Conversation.assistant_id == assistant.id,
                Conversation.organization_id == assistant.organization_id,
                Conversation.visitor_session_id == visitor_session_id,
            )
        )
    ).scalar_one_or_none()
    if conv is None:
        return PublicChatHistoryResponse(
            visitor_session_id=visitor_session_id,
            conversation_id=None,
            messages=[],
        )

    rows = (
        await session.execute(
            select(Message)
            .where(
                Message.conversation_id == conv.id,
                Message.organization_id == assistant.organization_id,
            )
            .order_by(Message.created_at.asc())
        )
    ).scalars().all()

    items: list[PublicMessageItem] = []
    for m in rows:
        dec = (
            AggregatedDecisionOutcome.model_validate(m.decision_summaries)
            if m.decision_summaries
            else None
        )
        cits = [CitationRef.model_validate(c) for c in (m.citations or [])]
        items.append(
            PublicMessageItem(
                id=m.id,
                role=m.role,  # type: ignore[arg-type]
                content=m.content,
                answer_status=m.answer_status,  # type: ignore[arg-type]
                needs_human_review=(
                    m.answer_status == "needs_human_review"
                    or m.answer_status == "insufficient_information"
                    or bool(dec and dec.needs_human_review)
                ),
                citations=cits,
                decision_summary=dec,
                created_at=m.created_at,
            )
        )

    return PublicChatHistoryResponse(
        visitor_session_id=visitor_session_id,
        conversation_id=conv.id,
        messages=items,
    )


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
