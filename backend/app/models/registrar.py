"""Registrar model."""

import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, Index, Numeric, String, Text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.contact import Contact
    from app.models.domain import Domain
    from app.models.finance import FinancialTransaction, Invoice, PriceGrid
    from app.models.host import Host
    from app.models.user import User


class RegistrarStatus(str, enum.Enum):
    """Registrar account status."""

    PENDING = "pending"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    TERMINATED = "terminated"


class Registrar(Base):
    """Registrar model."""

    __tablename__ = "registrars"

    # Basic info
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    status: Mapped[RegistrarStatus] = mapped_column(
        Enum(RegistrarStatus), default=RegistrarStatus.PENDING, nullable=False
    )

    # Contact information
    organization: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="MG")
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    fax: Mapped[str | None] = mapped_column(String(20), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Technical contact
    tech_email: Mapped[str] = mapped_column(String(255), nullable=False)
    tech_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # Abuse contact
    abuse_email: Mapped[str] = mapped_column(String(255), nullable=False)
    abuse_phone: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # EPP credentials
    epp_username: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    epp_password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    epp_certificate: Mapped[str | None] = mapped_column(Text, nullable=True)
    epp_certificate_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # API credentials
    api_key_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    api_key_prefix: Mapped[str | None] = mapped_column(String(8), nullable=True)

    # IP restrictions
    allowed_ips: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of IPs/CIDRs

    # Financial
    balance: Mapped[float] = mapped_column(Numeric(15, 2), default=0.00, nullable=False)
    credit_limit: Mapped[float] = mapped_column(Numeric(15, 2), default=0.00, nullable=False)
    low_balance_threshold: Mapped[float] = mapped_column(Numeric(15, 2), default=100.00, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="MGA", nullable=False)

    # Billing info
    billing_email: Mapped[str] = mapped_column(String(255), nullable=False)
    billing_contact: Mapped[str | None] = mapped_column(String(255), nullable=True)
    tax_id: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Limits
    max_domains: Mapped[int | None] = mapped_column(nullable=True)
    max_contacts: Mapped[int | None] = mapped_column(nullable=True)
    max_hosts: Mapped[int | None] = mapped_column(nullable=True)

    # Status tracking
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspension_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    terminated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    termination_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Notes
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="registrar")
    domains: Mapped[list["Domain"]] = relationship(back_populates="registrar")
    contacts: Mapped[list["Contact"]] = relationship(back_populates="registrar")
    hosts: Mapped[list["Host"]] = relationship(back_populates="registrar")
    transactions: Mapped[list["FinancialTransaction"]] = relationship(back_populates="registrar")
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="registrar")
    price_grids: Mapped[list["PriceGrid"]] = relationship(back_populates="registrar")

    __table_args__ = (
        Index("ix_registrars_status", "status"),
        Index("ix_registrars_code", "code"),
    )

    @property
    def available_balance(self) -> float:
        """Get available balance including credit limit."""
        return float(self.balance) + float(self.credit_limit)

    @property
    def is_active(self) -> bool:
        return self.status == RegistrarStatus.ACTIVE

    @property
    def can_operate(self) -> bool:
        """Check if registrar can perform operations."""
        return self.is_active and self.available_balance > 0
