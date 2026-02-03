"""Registrar schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.base import BaseSchema, IDSchema, TimestampSchema


class RegistrarBase(BaseSchema):
    """Base registrar schema."""

    name: str = Field(..., min_length=2, max_length=255)
    code: str = Field(..., min_length=2, max_length=20, pattern="^[A-Z0-9-]+$")
    organization: str = Field(..., min_length=2, max_length=255)
    address: str
    city: str = Field(..., min_length=2, max_length=100)
    country_code: str = Field(..., min_length=2, max_length=2, default="MG")
    postal_code: str | None = Field(None, max_length=20)
    email: EmailStr
    phone: str = Field(..., min_length=5, max_length=20)
    fax: str | None = Field(None, max_length=20)
    website: str | None = Field(None, max_length=255)
    tech_email: EmailStr
    tech_phone: str | None = Field(None, max_length=20)
    abuse_email: EmailStr
    abuse_phone: str | None = Field(None, max_length=20)
    billing_email: EmailStr
    billing_contact: str | None = Field(None, max_length=255)
    tax_id: str | None = Field(None, max_length=50)


class RegistrarCreate(RegistrarBase):
    """Registrar creation schema."""

    currency: str = Field(default="MGA", min_length=3, max_length=3)
    credit_limit: Decimal = Field(default=Decimal("0.00"), ge=0)
    low_balance_threshold: Decimal = Field(default=Decimal("100.00"), ge=0)


class RegistrarUpdate(BaseSchema):
    """Registrar update schema."""

    name: str | None = Field(None, min_length=2, max_length=255)
    organization: str | None = Field(None, min_length=2, max_length=255)
    address: str | None = None
    city: str | None = Field(None, min_length=2, max_length=100)
    country_code: str | None = Field(None, min_length=2, max_length=2)
    postal_code: str | None = Field(None, max_length=20)
    email: EmailStr | None = None
    phone: str | None = Field(None, min_length=5, max_length=20)
    fax: str | None = Field(None, max_length=20)
    website: str | None = Field(None, max_length=255)
    tech_email: EmailStr | None = None
    tech_phone: str | None = Field(None, max_length=20)
    abuse_email: EmailStr | None = None
    abuse_phone: str | None = Field(None, max_length=20)
    billing_email: EmailStr | None = None
    billing_contact: str | None = Field(None, max_length=255)
    tax_id: str | None = Field(None, max_length=50)
    credit_limit: Decimal | None = Field(None, ge=0)
    low_balance_threshold: Decimal | None = Field(None, ge=0)
    internal_notes: str | None = None


class RegistrarResponse(RegistrarBase, IDSchema, TimestampSchema):
    """Registrar response schema."""

    status: str
    balance: Decimal
    credit_limit: Decimal
    low_balance_threshold: Decimal
    currency: str
    activated_at: datetime | None = None
    suspended_at: datetime | None = None
    domain_count: int | None = None
    contact_count: int | None = None
    host_count: int | None = None


class RegistrarStatusUpdate(BaseSchema):
    """Schema for updating registrar status."""

    status: str = Field(..., pattern="^(active|suspended|terminated)$")
    reason: str | None = None


class RegistrarCredentialsResponse(BaseSchema):
    """Registrar credentials response (for admin only)."""

    epp_username: str | None = None
    api_key_prefix: str | None = None
    allowed_ips: list[str] | None = None


class RegistrarAPIKeyGenerate(BaseSchema):
    """Response for API key generation."""

    api_key: str
    api_key_prefix: str
    expires_at: datetime | None = None


class RegistrarEPPCredentials(BaseSchema):
    """EPP credentials setup."""

    epp_username: str = Field(..., min_length=4, max_length=100)
    epp_password: str = Field(..., min_length=12)
