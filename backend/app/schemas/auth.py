"""Authentication schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.base import BaseSchema


class LoginRequest(BaseSchema):
    """Login request schema."""

    username: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=8)
    totp_code: str | None = Field(None, min_length=6, max_length=6)


class LoginResponse(BaseSchema):
    """Login response schema."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserBasicInfo"
    requires_totp: bool = False


class RefreshTokenRequest(BaseSchema):
    """Refresh token request schema."""

    refresh_token: str


class TokenPayload(BaseSchema):
    """JWT token payload schema."""

    sub: str
    exp: datetime
    iat: datetime
    type: str  # access or refresh
    roles: list[str] | None = None
    registrar_id: UUID | None = None


class TOTPSetupResponse(BaseSchema):
    """TOTP setup response schema."""

    secret: str
    provisioning_uri: str
    qr_code_base64: str


class TOTPVerifyRequest(BaseSchema):
    """TOTP verification request schema."""

    code: str = Field(..., min_length=6, max_length=6)


class PasswordChangeRequest(BaseSchema):
    """Password change request schema."""

    current_password: str
    new_password: str = Field(..., min_length=12)
    confirm_password: str


class PasswordResetRequest(BaseSchema):
    """Password reset request schema."""

    email: EmailStr


class PasswordResetConfirm(BaseSchema):
    """Password reset confirmation schema."""

    token: str
    new_password: str = Field(..., min_length=12)
    confirm_password: str


class UserBasicInfo(BaseSchema):
    """Basic user info for login response."""

    id: UUID
    username: str
    email: str
    first_name: str
    last_name: str
    roles: list[str]
    registrar_id: UUID | None = None
    registrar_name: str | None = None
    totp_enabled: bool = False


# Update forward reference
LoginResponse.model_rebuild()
