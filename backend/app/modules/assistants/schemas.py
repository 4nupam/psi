"""Pydantic v2 schemas for assistant management and embed codes."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CreateAssistantRequest(BaseModel):
    """Create or configure an organization assistant."""

    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    welcome_message: str = Field(
        default="Hello! Ask me anything about our organization's policies and documents.",
        max_length=400,
    )


class AssistantResponse(BaseModel):
    """Assistant details returned to authenticated organization admins."""

    id: UUID
    organization_id: UUID
    name: str
    description: str | None = None
    token_prefix: str
    is_active: bool
    settings: dict[str, Any]
    assistant_url: str
    embed_url: str
    token_rotated_at: datetime
    created_at: datetime
    updated_at: datetime


class AssistantListResponse(BaseModel):
    """List of organization assistants."""

    items: list[AssistantResponse]


class EmbedCodeResponse(BaseModel):
    """Ready-to-use public assistant URL and embed snippets."""

    assistant_id: UUID
    assistant_name: str
    token_prefix: str
    assistant_url: str
    embed_url: str
    iframe_code: str
    javascript_code: str


class PublicAssistantMetadataResponse(BaseModel):
    """Publicly safe metadata returned to unauthenticated visitors."""

    assistant_id: UUID
    assistant_name: str
    organization_name: str
    description: str | None = None
    welcome_message: str
    is_active: bool
