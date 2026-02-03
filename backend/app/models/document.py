"""Document model for file storage."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DocumentType(str, enum.Enum):
    """Document types."""

    # Identity
    PASSPORT = "passport"
    NATIONAL_ID = "national_id"
    DRIVER_LICENSE = "driver_license"

    # Business
    BUSINESS_LICENSE = "business_license"
    CERTIFICATE_OF_INCORPORATION = "certificate_of_incorporation"
    TAX_CERTIFICATE = "tax_certificate"

    # EPP/Technical
    SSL_CERTIFICATE = "ssl_certificate"
    EPP_CERTIFICATE = "epp_certificate"

    # Financial
    INVOICE = "invoice"
    RECEIPT = "receipt"
    BANK_STATEMENT = "bank_statement"

    # Legal
    CONTRACT = "contract"
    AUTHORIZATION_LETTER = "authorization_letter"
    TRADEMARK_CERTIFICATE = "trademark_certificate"

    # Other
    OTHER = "other"


class Document(Base):
    """Document model for storing file references."""

    __tablename__ = "documents"

    # Owner
    owner_type: Mapped[str] = mapped_column(String(50), nullable=False)  # registrar, contact, user
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)

    # Document info
    document_type: Mapped[DocumentType] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # File info
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256

    # Metadata
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Verification
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Validity
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_documents_owner", "owner_type", "owner_id"),
        Index("ix_documents_type", "document_type"),
        Index("ix_documents_is_active", "is_active"),
    )

    @property
    def is_valid(self) -> bool:
        """Check if document is currently valid."""
        if not self.is_active:
            return False
        now = datetime.now(timezone.utc)
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        return True

    @property
    def is_expired(self) -> bool:
        """Check if document has expired."""
        if self.valid_until is None:
            return False
        return datetime.now(timezone.utc) > self.valid_until
