"""FastAPI router for authenticated assistant management and embed code generation."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db_session
from app.core.deps import AuthenticatedAdmin, get_current_admin
from app.modules.assistants.schemas import (
    AssistantListResponse,
    AssistantResponse,
    CreateAssistantRequest,
    EmbedCodeResponse,
)
from app.modules.assistants.service import AssistantService

router = APIRouter(prefix="/api/v1/assistants", tags=["Assistants"])


@router.post("", response_model=AssistantResponse, status_code=status.HTTP_201_CREATED)
async def create_assistant(
    payload: CreateAssistantRequest,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistantResponse:
    """Create a new organization assistant with a secure random token."""
    return await AssistantService(session).create_assistant(admin=admin, payload=payload)


@router.get("", response_model=AssistantListResponse)
async def list_assistants(
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistantListResponse:
    """List all assistants belonging to the authenticated organization."""
    return await AssistantService(session).list_assistants(admin=admin)


@router.get("/{assistant_id}", response_model=AssistantResponse)
async def get_assistant(
    assistant_id: UUID,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistantResponse:
    """Retrieve a single organization assistant."""
    return await AssistantService(session).get_assistant(
        admin=admin, assistant_id=assistant_id
    )


@router.post("/{assistant_id}/regenerate-token", response_model=AssistantResponse)
async def regenerate_assistant_token(
    assistant_id: UUID,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistantResponse:
    """Rotate the assistant token, immediately invalidating the previous URL."""
    return await AssistantService(session).regenerate_token(
        admin=admin, assistant_id=assistant_id
    )


@router.get("/{assistant_id}/embed", response_model=EmbedCodeResponse)
async def get_assistant_embed(
    assistant_id: UUID,
    admin: Annotated[AuthenticatedAdmin, Depends(get_current_admin)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> EmbedCodeResponse:
    """Return the assistant URL, iframe snippet, and JS embed code."""
    return await AssistantService(session).get_embed_code(
        admin=admin, assistant_id=assistant_id
    )
