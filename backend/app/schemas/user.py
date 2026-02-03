"""User schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.base import BaseSchema, IDSchema, TimestampSchema


class UserBase(BaseSchema):
    """Base user schema."""

    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: str | None = Field(None, max_length=20)


class UserCreate(UserBase):
    """User creation schema."""

    password: str = Field(..., min_length=12)
    registrar_id: UUID | None = None
    role_ids: list[UUID] | None = None
    is_active: bool = True


class UserUpdate(BaseSchema):
    """User update schema."""

    email: EmailStr | None = None
    first_name: str | None = Field(None, min_length=1, max_length=100)
    last_name: str | None = Field(None, min_length=1, max_length=100)
    phone: str | None = Field(None, max_length=20)
    is_active: bool | None = None
    role_ids: list[UUID] | None = None


class UserResponse(UserBase, IDSchema, TimestampSchema):
    """User response schema."""

    is_active: bool
    is_verified: bool
    is_superuser: bool
    totp_enabled: bool
    registrar_id: UUID | None = None
    registrar_name: str | None = None
    roles: list["RoleResponse"]
    last_login_at: datetime | None = None


class RoleBase(BaseSchema):
    """Base role schema."""

    name: str
    role_type: str
    description: str | None = None


class RoleCreate(RoleBase):
    """Role creation schema."""

    permissions: dict | None = None


class RoleResponse(RoleBase, IDSchema):
    """Role response schema."""

    is_system: bool


class UserRoleAssign(BaseSchema):
    """Schema for assigning roles to user."""

    role_ids: list[UUID]


# Update forward references
UserResponse.model_rebuild()
