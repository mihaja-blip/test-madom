"""System configuration models."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TLD(Base):
    """TLD (Top-Level Domain) model."""

    __tablename__ = "tlds"

    # TLD info
    name: Mapped[str] = mapped_column(String(63), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Restrictions
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)  # Open registration
    min_length: Mapped[int] = mapped_column(default=2, nullable=False)
    max_length: Mapped[int] = mapped_column(default=63, nullable=False)
    allowed_chars_regex: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Registration rules
    requires_local_presence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_trademark: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Pricing (default)
    default_create_price: Mapped[float] = mapped_column(default=0.00, nullable=False)
    default_renew_price: Mapped[float] = mapped_column(default=0.00, nullable=False)
    default_transfer_price: Mapped[float] = mapped_column(default=0.00, nullable=False)
    default_restore_price: Mapped[float] = mapped_column(default=0.00, nullable=False)

    # DNS
    primary_ns: Mapped[str | None] = mapped_column(String(255), nullable=True)
    secondary_ns: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array
    dnssec_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # WHOIS
    whois_server: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        Index("ix_tlds_is_active", "is_active"),
    )


class SystemSetting(Base):
    """System setting model for key-value configuration."""

    __tablename__ = "system_settings"

    # Key-value
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_type: Mapped[str] = mapped_column(String(20), default="string", nullable=False)  # string, int, bool, json

    # Metadata
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_editable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_system_settings_category", "category"),
    )

    def get_typed_value(self):
        """Get value with proper type conversion."""
        if self.value is None:
            return None
        if self.value_type == "int":
            return int(self.value)
        if self.value_type == "bool":
            return self.value.lower() in ("true", "1", "yes")
        if self.value_type == "json":
            import json
            return json.loads(self.value)
        return self.value


class ReservedDomain(Base):
    """Reserved domain model."""

    __tablename__ = "reserved_domains"

    # Domain pattern
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    tld: Mapped[str] = mapped_column(String(63), nullable=False, default="mg")
    is_pattern: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # If true, name is regex

    # Reservation type
    reservation_type: Mapped[str] = mapped_column(String(50), nullable=False)  # blocked, premium, reserved

    # Premium pricing (if applicable)
    premium_price: Mapped[float | None] = mapped_column(nullable=True)

    # Reason
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Who can register
    allowed_registrar_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_reserved_domains_name_tld", "name", "tld"),
        Index("ix_reserved_domains_type", "reservation_type"),
        Index("ix_reserved_domains_is_active", "is_active"),
    )


class IPWhitelist(Base):
    """IP whitelist model for access control."""

    __tablename__ = "ip_whitelists"

    # IP or CIDR
    ip_address: Mapped[str] = mapped_column(String(50), nullable=False)
    is_cidr: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Scope
    scope: Mapped[str] = mapped_column(String(50), default="global", nullable=False)  # global, registrar, user
    registrar_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    # Metadata
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Validity
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_ip_whitelists_ip_address", "ip_address"),
        Index("ix_ip_whitelists_scope", "scope"),
        Index("ix_ip_whitelists_registrar_id", "registrar_id"),
        Index("ix_ip_whitelists_is_active", "is_active"),
    )

    @property
    def is_valid(self) -> bool:
        """Check if whitelist entry is currently valid."""
        if not self.is_active:
            return False
        now = datetime.now(timezone.utc)
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        return True


class EmailTemplate(Base):
    """Email template model."""

    __tablename__ = "email_templates"

    # Template identifier
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)

    # Content
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    body_html: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Metadata
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    variables: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of available variables
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_email_templates_category", "category"),
    )
