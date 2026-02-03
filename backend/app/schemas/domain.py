"""Domain schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.base import BaseSchema, IDSchema, TimestampSchema


class DomainContactInput(BaseSchema):
    """Domain contact input schema."""

    contact_id: UUID
    contact_type: str = Field(..., pattern="^(registrant|admin|tech|billing)$")


class DomainHostInput(BaseSchema):
    """Domain host (nameserver) input schema."""

    host_id: UUID | None = None
    hostname: str | None = None  # For external nameservers


class DnssecInput(BaseSchema):
    """DNSSEC DS record input schema."""

    key_tag: int = Field(..., ge=0, le=65535)
    algorithm: int = Field(..., ge=1, le=255)
    digest_type: int = Field(..., ge=1, le=4)
    digest: str = Field(..., min_length=20, max_length=512)


class DomainBase(BaseSchema):
    """Base domain schema."""

    name: str = Field(..., min_length=2, max_length=63, pattern="^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
    tld: str = Field(default="mg", min_length=2, max_length=63)

    @field_validator("name")
    @classmethod
    def lowercase_name(cls, v: str) -> str:
        return v.lower()


class DomainCreate(DomainBase):
    """Domain creation schema."""

    period: int = Field(default=1, ge=1, le=10, description="Registration period in years")
    contacts: list[DomainContactInput]
    hosts: list[DomainHostInput] | None = None
    dnssec: list[DnssecInput] | None = None
    auto_renew: bool = True
    whois_privacy: bool = False


class DomainUpdate(BaseSchema):
    """Domain update schema."""

    contacts: list[DomainContactInput] | None = None
    hosts: list[DomainHostInput] | None = None
    dnssec: list[DnssecInput] | None = None
    auto_renew: bool | None = None
    whois_privacy: bool | None = None


class DomainRenew(BaseSchema):
    """Domain renewal schema."""

    period: int = Field(default=1, ge=1, le=10, description="Renewal period in years")
    current_expiration: datetime  # For validation


class DomainTransferRequest(BaseSchema):
    """Domain transfer request schema."""

    domain_name: str
    auth_code: str = Field(..., min_length=8, max_length=64)
    period: int = Field(default=1, ge=1, le=10)
    contacts: list[DomainContactInput] | None = None


class DomainTransferResponse(BaseSchema):
    """Domain transfer response schema."""

    action: str  # approve, reject, cancel
    reason: str | None = None


class DomainRestore(BaseSchema):
    """Domain restore (RGP) request schema."""

    restore_reason: str = Field(..., min_length=10, max_length=1000)
    other_info: str | None = None


class DomainStatusUpdate(BaseSchema):
    """Domain status update schema."""

    add_statuses: list[str] | None = None
    remove_statuses: list[str] | None = None


class DomainContactResponse(BaseSchema):
    """Domain contact response schema."""

    contact_id: UUID
    contact_type: str
    handle: str
    name: str
    email: str


class DomainHostResponse(BaseSchema):
    """Domain host response schema."""

    host_id: UUID
    hostname: str
    ipv4_addresses: list[str] | None = None
    ipv6_addresses: list[str] | None = None


class DnssecResponse(BaseSchema):
    """DNSSEC record response schema."""

    id: UUID
    key_tag: int
    algorithm: int
    algorithm_name: str
    digest_type: int
    digest_type_name: str
    digest: str


class DomainResponse(DomainBase, IDSchema, TimestampSchema):
    """Domain response schema."""

    registrar_id: UUID
    registrar_name: str | None = None
    statuses: list[str]
    registration_date: datetime
    expiration_date: datetime
    last_renewed_at: datetime | None = None
    last_transferred_at: datetime | None = None
    auto_renew: bool
    whois_privacy: bool
    contacts: list[DomainContactResponse] | None = None
    hosts: list[DomainHostResponse] | None = None
    dnssec_records: list[DnssecResponse] | None = None

    # Computed
    days_until_expiry: int | None = None
    is_expired: bool = False
    is_in_redemption: bool = False


class DomainAvailability(BaseSchema):
    """Domain availability check response."""

    domain_name: str
    tld: str
    available: bool
    reason: str | None = None  # If not available, why (registered, reserved, blocked)
    premium: bool = False
    premium_price: float | None = None


class DomainBulkCheck(BaseSchema):
    """Bulk domain availability check request."""

    domains: list[str] = Field(..., min_length=1, max_length=50)


class DomainBulkCheckResponse(BaseSchema):
    """Bulk domain availability check response."""

    results: list[DomainAvailability]
