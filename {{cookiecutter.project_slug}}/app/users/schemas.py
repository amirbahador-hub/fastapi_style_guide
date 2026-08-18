"""Request and response schemas. One schema per direction, never shared.

A response schema is not a request schema with extra fields: sharing one makes
it too easy to accept a field you meant to only ever return (`id`, `role`).
"""

from __future__ import annotations

from pydantic import EmailStr, Field, SecretStr

from app.core.database.base import UserId
from app.core.schema import UNSET, BaseSchema, PatchSchema
from app.security.roles import Role
from app.types import String255

from .models import User


class RegisterUserRequest(BaseSchema):
    email: EmailStr = Field(..., description="Email address, unique across the system.")
    password: SecretStr = Field(..., description="Plain password, validated then hashed.")
    first_name: String255
    last_name: String255
    role: Role = Field(default=Role.VIEWER, description="Role granted to the new user.")


class LoginRequest(BaseSchema):
    email: EmailStr
    password: SecretStr


class UpdateUserRequest(PatchSchema):
    first_name: String255 = Field(default=UNSET)
    last_name: String255 = Field(default=UNSET)
    role: Role = Field(default=UNSET)
    is_active: bool = Field(default=UNSET)


class ChangePasswordRequest(BaseSchema):
    current_password: SecretStr
    new_password: SecretStr


class UserResponse(BaseSchema):
    id: UserId
    email: EmailStr
    first_name: String255
    last_name: String255
    role: str
    is_active: bool

    @classmethod
    def from_orm(cls, instance: User) -> UserResponse:
        return cls(
            id=instance.id,
            email=instance.email,
            first_name=instance.first_name,
            last_name=instance.last_name,
            role=instance.role,
            is_active=instance.is_active,
        )


class TokenResponse(BaseSchema):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
