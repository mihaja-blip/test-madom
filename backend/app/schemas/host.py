"""Host (nameserver) schemas."""

from uuid import UUID

from pydantic import Field, field_validator
import ipaddress

from app.schemas.base import BaseSchema, IDSchema, TimestampSchema


class HostBase(BaseSchema):
    """Base host schema."""

    name: str = Field(..., min_length=4, max_length=255)

    @field_validator("name")
    @classmethod
    def lowercase_name(cls, v: str) -> str:
        return v.lower()


class HostCreate(HostBase):
    """Host creation schema."""

    ipv4_addresses: list[str] | None = Field(None, max_length=13)
    ipv6_addresses: list[str] | None = Field(None, max_length=13)

    @field_validator("ipv4_addresses")
    @classmethod
    def validate_ipv4(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        validated = []
        for ip in v:
            try:
                addr = ipaddress.IPv4Address(ip)
                validated.append(str(addr))
            except ipaddress.AddressValueError:
                raise ValueError(f"Invalid IPv4 address: {ip}")
        return validated

    @field_validator("ipv6_addresses")
    @classmethod
    def validate_ipv6(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        validated = []
        for ip in v:
            try:
                addr = ipaddress.IPv6Address(ip)
                validated.append(str(addr))
            except ipaddress.AddressValueError:
                raise ValueError(f"Invalid IPv6 address: {ip}")
        return validated


class HostUpdate(BaseSchema):
    """Host update schema."""

    ipv4_addresses: list[str] | None = None
    ipv6_addresses: list[str] | None = None

    @field_validator("ipv4_addresses")
    @classmethod
    def validate_ipv4(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        validated = []
        for ip in v:
            try:
                addr = ipaddress.IPv4Address(ip)
                validated.append(str(addr))
            except ipaddress.AddressValueError:
                raise ValueError(f"Invalid IPv4 address: {ip}")
        return validated

    @field_validator("ipv6_addresses")
    @classmethod
    def validate_ipv6(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        validated = []
        for ip in v:
            try:
                addr = ipaddress.IPv6Address(ip)
                validated.append(str(addr))
            except ipaddress.AddressValueError:
                raise ValueError(f"Invalid IPv6 address: {ip}")
        return validated


class HostResponse(HostBase, IDSchema, TimestampSchema):
    """Host response schema."""

    registrar_id: UUID
    registrar_name: str | None = None
    statuses: list[str]
    ipv4_addresses: list[str] | None = None
    ipv6_addresses: list[str] | None = None
    is_glue: bool = False
    parent_domain: str | None = None
    linked_domains_count: int | None = None


class HostStatusUpdate(BaseSchema):
    """Host status update schema."""

    add_statuses: list[str] | None = None
    remove_statuses: list[str] | None = None
