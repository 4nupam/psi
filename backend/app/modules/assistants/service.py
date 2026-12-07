"""Business logic for assistant creation, token rotation, and embed snippet generation."""

import html
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import AuthenticatedAdmin
from app.core.exceptions import AppError
from app.core.security import (
    decrypt_assistant_token,
    generate_assistant_token,
    hash_assistant_token,
)
from app.db.models import Assistant
from app.modules.assistants.repository import AssistantRepository
from app.modules.assistants.schemas import (
    AssistantListResponse,
    AssistantResponse,
    CreateAssistantRequest,
    EmbedCodeResponse,
    PublicAssistantMetadataResponse,
)


class AssistantService:
    """Manages tenant assistants, opaque tokens, and iframe embed snippets."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = AssistantRepository(session)
        self.settings = get_settings()

    def _build_urls(self, raw_token: str) -> tuple[str, str]:
        base = self.settings.public_app_base_url.rstrip("/")
        return f"{base}/assistant/{raw_token}", f"{base}/embed/{raw_token}"

    def _to_response(
        self, assistant: Assistant, raw_token: str | None = None
    ) -> AssistantResponse:
        token = raw_token or decrypt_assistant_token(assistant.token_encrypted)
        assistant_url, embed_url = self._build_urls(token)
        return AssistantResponse(
            id=assistant.id,
            organization_id=assistant.organization_id,
            name=assistant.name,
            description=assistant.description,
            token_prefix=assistant.token_prefix,
            is_active=assistant.is_active,
            settings=assistant.settings or {},
            assistant_url=assistant_url,
            embed_url=embed_url,
            token_rotated_at=assistant.token_rotated_at,
            created_at=assistant.created_at,
            updated_at=assistant.updated_at,
        )

    async def create_assistant(
        self, *, admin: AuthenticatedAdmin, payload: CreateAssistantRequest
    ) -> AssistantResponse:
        raw_token, token_hash, token_encrypted, token_prefix = generate_assistant_token()
        assistant = await self.repo.create(
            organization_id=admin.organization_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            token_hash=token_hash,
            token_encrypted=token_encrypted,
            token_prefix=token_prefix,
            settings={"welcome_message": payload.welcome_message.strip()},
        )
        await self.session.commit()
        await self.session.refresh(assistant)
        return self._to_response(assistant, raw_token=raw_token)

    async def list_assistants(self, *, admin: AuthenticatedAdmin) -> AssistantListResponse:
        items = await self.repo.list_for_org(admin.organization_id)
        return AssistantListResponse(items=[self._to_response(a) for a in items])

    async def get_assistant(
        self, *, admin: AuthenticatedAdmin, assistant_id: UUID
    ) -> AssistantResponse:
        assistant = await self.repo.get_for_org(assistant_id, admin.organization_id)
        if assistant is None:
            raise AppError(
                code="ASSISTANT_NOT_FOUND",
                message="Assistant not found.",
                status_code=404,
            )
        return self._to_response(assistant)

    async def regenerate_token(
        self, *, admin: AuthenticatedAdmin, assistant_id: UUID
    ) -> AssistantResponse:
        assistant = await self.repo.get_for_org(assistant_id, admin.organization_id)
        if assistant is None:
            raise AppError(
                code="ASSISTANT_NOT_FOUND",
                message="Assistant not found.",
                status_code=404,
            )
        raw_token, token_hash, token_encrypted, token_prefix = generate_assistant_token()
        await self.repo.rotate_token(
            assistant,
            token_hash=token_hash,
            token_encrypted=token_encrypted,
            token_prefix=token_prefix,
        )
        await self.session.commit()
        await self.session.refresh(assistant)
        return self._to_response(assistant, raw_token=raw_token)

    async def get_embed_code(
        self, *, admin: AuthenticatedAdmin, assistant_id: UUID
    ) -> EmbedCodeResponse:
        assistant = await self.repo.get_for_org(assistant_id, admin.organization_id)
        if assistant is None:
            raise AppError(
                code="ASSISTANT_NOT_FOUND",
                message="Assistant not found.",
                status_code=404,
            )
        raw_token = decrypt_assistant_token(assistant.token_encrypted)
        assistant_url, embed_url = self._build_urls(raw_token)
        safe_title = html.escape(assistant.name, quote=True)
        iframe_code = (
            f'<iframe\n'
            f'  src="{embed_url}"\n'
            f'  title="{safe_title}"\n'
            f'  width="420"\n'
            f'  height="640"\n'
            f'  style="border: 1px solid #e2e8f0; border-radius: 16px; box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);"\n'
            f'  allow="clipboard-write"\n'
            f'></iframe>'
        )
        javascript_code = (
            f'<div id="decisionkb-widget"></div>\n'
            f'<script>\n'
            f'  (function () {{\n'
            f'    var f = document.createElement("iframe");\n'
            f'    f.src = "{embed_url}";\n'
            f'    f.title = "{safe_title}";\n'
            f'    f.style.cssText = "position:fixed;bottom:20px;right:20px;width:400px;height:600px;border:1px solid #e2e8f0;border-radius:16px;box-shadow:0 12px 32px rgba(15,23,42,0.14);z-index:9999;";\n'
            f'    document.getElementById("decisionkb-widget").appendChild(f);\n'
            f'  }})();\n'
            f'</script>'
        )
        return EmbedCodeResponse(
            assistant_id=assistant.id,
            assistant_name=assistant.name,
            token_prefix=assistant.token_prefix,
            assistant_url=assistant_url,
            embed_url=embed_url,
            iframe_code=iframe_code,
            javascript_code=javascript_code,
        )

    async def resolve_public_assistant(self, raw_token: str) -> Assistant:
        cleaned = raw_token.strip()
        if not cleaned or not cleaned.startswith("ast_"):
            raise AppError(
                code="INVALID_ASSISTANT_TOKEN",
                message="Invalid or expired assistant token.",
                status_code=404,
            )
        token_hash = hash_assistant_token(cleaned)
        assistant = await self.repo.get_active_by_token_hash(token_hash)
        if assistant is None:
            raise AppError(
                code="INVALID_ASSISTANT_TOKEN",
                message="Invalid or expired assistant token.",
                status_code=404,
            )
        return assistant

    @staticmethod
    def to_public_metadata(assistant: Assistant) -> PublicAssistantMetadataResponse:
        settings = assistant.settings or {}
        return PublicAssistantMetadataResponse(
            assistant_id=assistant.id,
            assistant_name=assistant.name,
            organization_name=assistant.organization.name,
            description=assistant.description,
            welcome_message=str(
                settings.get(
                    "welcome_message",
                    "Hello! Ask me anything about our organization's policies and documents.",
                )
            ),
            is_active=assistant.is_active,
        )
