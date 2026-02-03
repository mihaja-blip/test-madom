"""DNSSEC model."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.domain import Domain


class DnssecAlgorithm(int, enum.Enum):
    """DNSSEC algorithms."""

    RSAMD5 = 1
    DSA = 3
    RSASHA1 = 5
    DSA_NSEC3_SHA1 = 6
    RSASHA1_NSEC3_SHA1 = 7
    RSASHA256 = 8
    RSASHA512 = 10
    ECC_GOST = 12
    ECDSAP256SHA256 = 13
    ECDSAP384SHA384 = 14
    ED25519 = 15
    ED448 = 16


class DnssecDigestType(int, enum.Enum):
    """DNSSEC digest types."""

    SHA1 = 1
    SHA256 = 2
    GOST = 3
    SHA384 = 4


class DnssecRecord(Base):
    """DNSSEC DS record model."""

    __tablename__ = "dnssec_records"

    domain_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("domains.id", ondelete="CASCADE"), nullable=False
    )

    # DS record fields
    key_tag: Mapped[int] = mapped_column(Integer, nullable=False)
    algorithm: Mapped[int] = mapped_column(Integer, nullable=False)  # DnssecAlgorithm value
    digest_type: Mapped[int] = mapped_column(Integer, nullable=False)  # DnssecDigestType value
    digest: Mapped[str] = mapped_column(String(512), nullable=False)

    # Optional: full DNSKEY if provided
    flags: Mapped[int | None] = mapped_column(Integer, nullable=True)
    protocol: Mapped[int | None] = mapped_column(Integer, nullable=True)
    public_key: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    domain: Mapped["Domain"] = relationship(back_populates="dnssec_records")

    __table_args__ = (
        Index("ix_dnssec_records_domain_id", "domain_id"),
        Index(
            "ix_dnssec_records_domain_keytag",
            "domain_id",
            "key_tag",
            "algorithm",
            "digest_type",
            unique=True,
        ),
    )

    @property
    def ds_record(self) -> str:
        """Get DS record in BIND format."""
        return f"{self.key_tag} {self.algorithm} {self.digest_type} {self.digest}"

    @property
    def algorithm_name(self) -> str:
        """Get algorithm name."""
        try:
            return DnssecAlgorithm(self.algorithm).name
        except ValueError:
            return f"UNKNOWN({self.algorithm})"

    @property
    def digest_type_name(self) -> str:
        """Get digest type name."""
        try:
            return DnssecDigestType(self.digest_type).name
        except ValueError:
            return f"UNKNOWN({self.digest_type})"
