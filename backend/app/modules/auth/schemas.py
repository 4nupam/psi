"""Pydantic v2 request and response schemas for authentication."""

from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    """Register a new organization and its primary administrator."""

    organization_name: str = Field(min_length=2, max_length=160)
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("organization_name", "full_name")
    @classmethod
    def strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    """Authenticate an existing organization user."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserSummary(BaseModel):
    """Publicly safe authenticated user representation."""

    id: UUID
    email: EmailStr
    full_name: str
    role: str


class OrganizationSummary(BaseModel):
    """Organization summary returned on auth and profile endpoints."""

    id: UUID
    name: str
    slug: str
    max_documents: int


class AuthResponse(BaseModel):
    """Token and profile payload returned after registration or login."""

    access_token: str
    token_type: str = "bearer"
    user: UserSummary
    organization: OrganizationSummary


class MeResponse(BaseModel):
    """Current authenticated session profile."""

    user: UserSummary
    organization: OrganizationSummary
