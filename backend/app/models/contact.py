"""Contact model."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.domain import DomainContact
    from app.models.registrar import Registrar


class ContactRole(str, enum.Enum):
    """Contact role types."""

    REGISTRANT = "registrant"
    ADMIN = "admin"
    TECH = "tech"
    BILLING = "billing"


class ContactStatus(str, enum.Enum):
    """Contact status types."""

    OK = "ok"
    CLIENT_DELETE_PROHIBITED = "clientDeleteProhibited"
    CLIENT_UPDATE_PROHIBITED = "clientUpdateProhibited"
    SERVER_DELETE_PROHIBITED = "serverDeleteProhibited"
    SERVER_UPDATE_PROHIBITED = "serverUpdateProhibited"
    LINKED = "linked"
    PENDING_DELETE = "pendingDelete"


class Contact(Base):
    """Contact model."""

    __tablename__ = "contacts"

    # Handle (unique identifier)
    handle: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)

    # Registrar
    registrar_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="RESTRICT"), nullable=False
    )

    # Status
    statuses: Mapped[str] = mapped_column(Text, default="ok", nullable=False)  # Comma-separated

    # Contact type
    contact_type: Mapped[str] = mapped_column(String(20), default="individual", nullable=False)  # individual, organization

    # Personal info
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Address
    street1: Mapped[str] = mapped_column(String(255), nullable=False)
    street2: Mapped[str | None] = mapped_column(String(255), nullable=True)
    street3: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state_province: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, default="MG")

    # Contact details
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    phone_ext: Mapped[str | None] = mapped_column(String(10), nullable=True)
    fax: Mapped[str | None] = mapped_column(String(30), nullable=True)
    fax_ext: Mapped[str | None] = mapped_column(String(10), nullable=True)

    # Internationalized data (Unicode)
    name_loc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    organization_loc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    street1_loc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    street2_loc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    street3_loc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city_loc: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state_province_loc: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Verification
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # ID verification
    id_type: Mapped[str | None] = mapped_column(String(50), nullable=True)  # passport, national_id, etc.
    id_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    id_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    id_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Auth
    auth_code: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Disclose policy (WHOIS privacy)
    disclose_name: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    disclose_organization: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    disclose_address: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disclose_phone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disclose_fax: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disclose_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    registrar: Mapped["Registrar"] = relationship(back_populates="contacts")
    domain_associations: Mapped[list["DomainContact"]] = relationship(
        back_populates="contact", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_contacts_registrar_id", "registrar_id"),
        Index("ix_contacts_email", "email"),
        Index("ix_contacts_name", "name"),
    )

    @property
    def status_list(self) -> list[str]:
        """Get status as list."""
        if not self.statuses:
            return ["ok"]
        return [s.strip() for s in self.statuses.split(",")]

    @property
    def is_linked(self) -> bool:
        """Check if contact is linked to any domains."""
        return len(self.domain_associations) > 0

    def has_status(self, status: ContactStatus) -> bool:
        return status.value in self.status_list

    @property
    def formatted_phone(self) -> str:
        """Get formatted phone number."""
        if self.phone_ext:
            return f"{self.phone} x{self.phone_ext}"
        return self.phone

    @property
    def full_address(self) -> str:
        """Get full address as string."""
        parts = [self.street1]
        if self.street2:
            parts.append(self.street2)
        if self.street3:
            parts.append(self.street3)
        parts.append(f"{self.city}, {self.state_province or ''} {self.postal_code or ''}".strip())
        parts.append(self.country_code)
        return "\n".join(parts)
