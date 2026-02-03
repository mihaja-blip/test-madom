"""Domain model and related models."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.contact import Contact
    from app.models.dnssec import DnssecRecord
    from app.models.host import Host
    from app.models.registrar import Registrar


class DomainStatus(str, enum.Enum):
    """Domain status flags (EPP-like)."""

    # Client statuses
    CLIENT_DELETE_PROHIBITED = "clientDeleteProhibited"
    CLIENT_HOLD = "clientHold"
    CLIENT_RENEW_PROHIBITED = "clientRenewProhibited"
    CLIENT_TRANSFER_PROHIBITED = "clientTransferProhibited"
    CLIENT_UPDATE_PROHIBITED = "clientUpdateProhibited"

    # Server statuses
    SERVER_DELETE_PROHIBITED = "serverDeleteProhibited"
    SERVER_HOLD = "serverHold"
    SERVER_RENEW_PROHIBITED = "serverRenewProhibited"
    SERVER_TRANSFER_PROHIBITED = "serverTransferProhibited"
    SERVER_UPDATE_PROHIBITED = "serverUpdateProhibited"

    # Lifecycle statuses
    OK = "ok"
    INACTIVE = "inactive"
    PENDING_CREATE = "pendingCreate"
    PENDING_DELETE = "pendingDelete"
    PENDING_RENEW = "pendingRenew"
    PENDING_TRANSFER = "pendingTransfer"
    PENDING_UPDATE = "pendingUpdate"
    PENDING_RESTORE = "pendingRestore"

    # RGP statuses
    REDEMPTION_PERIOD = "redemptionPeriod"
    PENDING_RESTORE_REPORT = "pendingRestoreReport"
    AUTO_RENEW_PERIOD = "autoRenewPeriod"
    RENEW_PERIOD = "renewPeriod"
    TRANSFER_PERIOD = "transferPeriod"
    ADD_PERIOD = "addPeriod"


class DomainContactType(str, enum.Enum):
    """Domain contact role types."""

    REGISTRANT = "registrant"
    ADMIN = "admin"
    TECH = "tech"
    BILLING = "billing"


class Domain(Base):
    """Domain model."""

    __tablename__ = "domains"

    # Domain name
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    name_idn: Mapped[str | None] = mapped_column(String(255), nullable=True)  # Internationalized form
    tld: Mapped[str] = mapped_column(String(63), nullable=False, default="mg")

    # Registrar
    registrar_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="RESTRICT"), nullable=False
    )

    # Status
    statuses: Mapped[str] = mapped_column(Text, default="ok", nullable=False)  # JSON array of DomainStatus

    # Lifecycle dates
    registration_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    expiration_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_renewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_transferred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # RGP (Redemption Grace Period)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    redemption_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pending_delete_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    purge_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Transfer
    auth_code: Mapped[str] = mapped_column(String(64), nullable=False)
    auth_code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    transfer_lock_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pending_transfer_registrar_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="SET NULL"), nullable=True
    )
    transfer_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # WHOIS
    whois_privacy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Auto-renew
    auto_renew: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Zone info
    zone_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    zone_serial: Mapped[int | None] = mapped_column(nullable=True)

    # Relationships
    registrar: Mapped["Registrar"] = relationship(
        back_populates="domains", foreign_keys=[registrar_id]
    )
    contacts: Mapped[list["DomainContact"]] = relationship(
        back_populates="domain", cascade="all, delete-orphan"
    )
    hosts: Mapped[list["DomainHost"]] = relationship(
        back_populates="domain", cascade="all, delete-orphan"
    )
    dnssec_records: Mapped[list["DnssecRecord"]] = relationship(
        back_populates="domain", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_domains_name_tld", "name", "tld", unique=True),
        Index("ix_domains_registrar_id", "registrar_id"),
        Index("ix_domains_expiration_date", "expiration_date"),
        Index("ix_domains_tld", "tld"),
    )

    @property
    def fqdn(self) -> str:
        """Get fully qualified domain name."""
        return f"{self.name}.{self.tld}"

    @property
    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self.expiration_date

    @property
    def is_in_redemption(self) -> bool:
        return self.redemption_expires_at is not None and datetime.now(timezone.utc) < self.redemption_expires_at

    @property
    def is_pending_delete(self) -> bool:
        return self.pending_delete_at is not None

    @property
    def status_list(self) -> list[str]:
        """Get status as list."""
        if not self.statuses:
            return ["ok"]
        return [s.strip() for s in self.statuses.split(",")]

    def has_status(self, status: DomainStatus) -> bool:
        return status.value in self.status_list

    def add_status(self, status: DomainStatus) -> None:
        statuses = set(self.status_list)
        statuses.add(status.value)
        if status != DomainStatus.OK and DomainStatus.OK.value in statuses:
            statuses.remove(DomainStatus.OK.value)
        self.statuses = ",".join(sorted(statuses))

    def remove_status(self, status: DomainStatus) -> None:
        statuses = set(self.status_list)
        statuses.discard(status.value)
        if not statuses:
            statuses.add(DomainStatus.OK.value)
        self.statuses = ",".join(sorted(statuses))


class DomainContact(Base):
    """Domain-Contact association model."""

    __tablename__ = "domain_contacts"

    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("domains.id", ondelete="CASCADE"), nullable=False
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("contacts.id", ondelete="RESTRICT"), nullable=False
    )
    contact_type: Mapped[DomainContactType] = mapped_column(
        Enum(DomainContactType), nullable=False
    )

    # Relationships
    domain: Mapped["Domain"] = relationship(back_populates="contacts")
    contact: Mapped["Contact"] = relationship(back_populates="domain_associations")

    __table_args__ = (
        Index(
            "ix_domain_contacts_domain_type",
            "domain_id",
            "contact_type",
            unique=True,
        ),
        Index("ix_domain_contacts_contact_id", "contact_id"),
    )


class DomainHost(Base):
    """Domain-Host association model (nameservers)."""

    __tablename__ = "domain_hosts"

    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("domains.id", ondelete="CASCADE"), nullable=False
    )
    host_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("hosts.id", ondelete="RESTRICT"), nullable=False
    )
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)

    # Relationships
    domain: Mapped["Domain"] = relationship(back_populates="hosts")
    host: Mapped["Host"] = relationship(back_populates="domain_associations")

    __table_args__ = (
        Index("ix_domain_hosts_domain_id", "domain_id"),
        Index("ix_domain_hosts_host_id", "host_id"),
        Index("ix_domain_hosts_domain_host", "domain_id", "host_id", unique=True),
    )
