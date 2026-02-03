"""Host (nameserver) model."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import INET, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.domain import DomainHost
    from app.models.registrar import Registrar


class HostStatus(str, enum.Enum):
    """Host status types."""

    OK = "ok"
    CLIENT_DELETE_PROHIBITED = "clientDeleteProhibited"
    CLIENT_UPDATE_PROHIBITED = "clientUpdateProhibited"
    SERVER_DELETE_PROHIBITED = "serverDeleteProhibited"
    SERVER_UPDATE_PROHIBITED = "serverUpdateProhibited"
    LINKED = "linked"
    PENDING_DELETE = "pendingDelete"


class Host(Base):
    """Host (nameserver) model."""

    __tablename__ = "hosts"

    # Hostname
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)

    # Registrar
    registrar_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="RESTRICT"), nullable=False
    )

    # Status
    statuses: Mapped[str] = mapped_column(Text, default="ok", nullable=False)  # Comma-separated

    # IP addresses (glue records) - stored as JSON array
    ipv4_addresses: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array
    ipv6_addresses: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array

    # Glue record flag (required if host is subordinate to a domain)
    is_glue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Parent domain (for glue records)
    parent_domain: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    registrar: Mapped["Registrar"] = relationship(back_populates="hosts")
    domain_associations: Mapped[list["DomainHost"]] = relationship(
        back_populates="host", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_hosts_registrar_id", "registrar_id"),
        Index("ix_hosts_parent_domain", "parent_domain"),
    )

    @property
    def status_list(self) -> list[str]:
        """Get status as list."""
        if not self.statuses:
            return ["ok"]
        return [s.strip() for s in self.statuses.split(",")]

    @property
    def is_linked(self) -> bool:
        """Check if host is linked to any domains."""
        return len(self.domain_associations) > 0

    def has_status(self, status: HostStatus) -> bool:
        return status.value in self.status_list

    @property
    def ipv4_list(self) -> list[str]:
        """Get IPv4 addresses as list."""
        if not self.ipv4_addresses:
            return []
        import json
        try:
            return json.loads(self.ipv4_addresses)
        except json.JSONDecodeError:
            return []

    @property
    def ipv6_list(self) -> list[str]:
        """Get IPv6 addresses as list."""
        if not self.ipv6_addresses:
            return []
        import json
        try:
            return json.loads(self.ipv6_addresses)
        except json.JSONDecodeError:
            return []

    def set_ipv4_addresses(self, addresses: list[str]) -> None:
        """Set IPv4 addresses from list."""
        import json
        self.ipv4_addresses = json.dumps(addresses) if addresses else None

    def set_ipv6_addresses(self, addresses: list[str]) -> None:
        """Set IPv6 addresses from list."""
        import json
        self.ipv6_addresses = json.dumps(addresses) if addresses else None

    @property
    def requires_glue(self) -> bool:
        """Check if host requires glue records (subordinate to a TLD)."""
        # If the host ends with a managed TLD, it needs glue records
        return self.is_glue
