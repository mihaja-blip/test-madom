"""Contact schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import EmailStr, Field, field_validator

from app.schemas.base import BaseSchema, IDSchema, TimestampSchema


class ContactBase(BaseSchema):
    """Base contact schema."""

    contact_type: str = Field(default="individual", pattern="^(individual|organization)$")
    name: str = Field(..., min_length=2, max_length=255)
    organization: str | None = Field(None, max_length=255)

    # Address
    street1: str = Field(..., min_length=2, max_length=255)
    street2: str | None = Field(None, max_length=255)
    street3: str | None = Field(None, max_length=255)
    city: str = Field(..., min_length=2, max_length=100)
    state_province: str | None = Field(None, max_length=100)
    postal_code: str | None = Field(None, max_length=20)
    country_code: str = Field(..., min_length=2, max_length=2, default="MG")

    # Contact info
    email: EmailStr
    phone: str = Field(..., min_length=5, max_length=30)
    phone_ext: str | None = Field(None, max_length=10)
    fax: str | None = Field(None, max_length=30)
    fax_ext: str | None = Field(None, max_length=10)

    @field_validator("country_code")
    @classmethod
    def uppercase_country(cls, v: str) -> str:
        return v.upper()


class ContactCreate(ContactBase):
    """Contact creation schema."""

    handle: str | None = Field(None, min_length=4, max_length=32, pattern="^[A-Z0-9-]+$")

    # Localized (Unicode) fields
    name_loc: str | None = Field(None, max_length=255)
    organization_loc: str | None = Field(None, max_length=255)
    street1_loc: str | None = Field(None, max_length=255)
    street2_loc: str | None = Field(None, max_length=255)
    street3_loc: str | None = Field(None, max_length=255)
    city_loc: str | None = Field(None, max_length=100)
    state_province_loc: str | None = Field(None, max_length=100)

    # Disclose preferences
    disclose_name: bool = True
    disclose_organization: bool = True
    disclose_address: bool = False
    disclose_phone: bool = False
    disclose_fax: bool = False
    disclose_email: bool = False

    @field_validator("handle")
    @classmethod
    def uppercase_handle(cls, v: str | None) -> str | None:
        return v.upper() if v else None


class ContactUpdate(BaseSchema):
    """Contact update schema."""

    name: str | None = Field(None, min_length=2, max_length=255)
    organization: str | None = Field(None, max_length=255)

    # Address
    street1: str | None = Field(None, min_length=2, max_length=255)
    street2: str | None = Field(None, max_length=255)
    street3: str | None = Field(None, max_length=255)
    city: str | None = Field(None, min_length=2, max_length=100)
    state_province: str | None = Field(None, max_length=100)
    postal_code: str | None = Field(None, max_length=20)
    country_code: str | None = Field(None, min_length=2, max_length=2)

    # Contact info
    email: EmailStr | None = None
    phone: str | None = Field(None, min_length=5, max_length=30)
    phone_ext: str | None = Field(None, max_length=10)
    fax: str | None = Field(None, max_length=30)
    fax_ext: str | None = Field(None, max_length=10)

    # Localized fields
    name_loc: str | None = Field(None, max_length=255)
    organization_loc: str | None = Field(None, max_length=255)
    street1_loc: str | None = Field(None, max_length=255)
    street2_loc: str | None = Field(None, max_length=255)
    street3_loc: str | None = Field(None, max_length=255)
    city_loc: str | None = Field(None, max_length=100)
    state_province_loc: str | None = Field(None, max_length=100)

    # Disclose preferences
    disclose_name: bool | None = None
    disclose_organization: bool | None = None
    disclose_address: bool | None = None
    disclose_phone: bool | None = None
    disclose_fax: bool | None = None
    disclose_email: bool | None = None


class ContactResponse(ContactBase, IDSchema, TimestampSchema):
    """Contact response schema."""

    handle: str
    registrar_id: UUID
    registrar_name: str | None = None
    statuses: list[str]

    # Verification status
    email_verified: bool = False
    phone_verified: bool = False
    id_verified: bool = False

    # Linked domains count
    linked_domains_count: int | None = None

    # Disclose settings
    disclose_name: bool
    disclose_organization: bool
    disclose_address: bool
    disclose_phone: bool
    disclose_fax: bool
    disclose_email: bool


class ContactMerge(BaseSchema):
    """Contact merge request schema."""

    source_contact_ids: list[UUID] = Field(..., min_length=1, max_length=10)
    target_contact_id: UUID


class ContactVerifyEmail(BaseSchema):
    """Contact email verification request."""

    verification_code: str = Field(..., min_length=6, max_length=10)


class ContactVerifyResponse(BaseSchema):
    """Contact verification response."""

    verified: bool
    verification_type: str
    verified_at: datetime | None = None
