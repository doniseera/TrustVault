from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class UserRegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ShareCreateRequest(BaseModel):
    recipient_email: EmailStr | None = None
    recipient_id: int | None = Field(default=None, ge=1)
    permission: Literal["view", "download"]

    @model_validator(mode="after")
    def validate_recipient_identifier(self) -> ShareCreateRequest:
        if self.recipient_email is None and self.recipient_id is None:
            raise ValueError("Either recipient_email or recipient_id must be provided.")
        return self


class ShareUpdateRequest(BaseModel):
    permission: Literal["view", "download"]


class ShareOut(BaseModel):
    id: int
    document_id: int
    recipient_id: int
    recipient_name: str
    recipient_email: EmailStr
    permission: Literal["view", "download"]
    is_revoked: bool
    created_at: datetime
    updated_at: datetime
    revoked_at: datetime | None = None


class DocumentOut(BaseModel):
    id: int
    title: str
    description: str | None = None
    original_filename: str
    content_type: str
    file_size: int
    sha256_hash: str
    owner_id: int
    owner_name: str
    owner_email: EmailStr
    permission: Literal["owner", "view", "download"]
    can_preview: bool
    can_download: bool
    can_manage_shares: bool
    active_share_count: int = 0
    created_at: datetime


class DocumentDetailOut(DocumentOut):
    shares: list[ShareOut] | None = None


class DocumentListResponse(BaseModel):
    owned: list[DocumentOut]
    shared_with_me: list[DocumentOut]


class PreviewResponse(BaseModel):
    document_id: int
    original_filename: str
    content_type: str
    preview_type: Literal["text", "metadata"]
    content: str | None = None
    message: str | None = None


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int | None = None
    document_title: str | None = None
    actor_id: int | None = None
    actor_email: str | None = None
    action: str
    result: Literal["allowed", "denied"]
    reason: str | None = None
    created_at: datetime
