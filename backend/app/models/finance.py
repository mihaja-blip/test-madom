"""Financial models."""

import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.registrar import Registrar


class TransactionType(str, enum.Enum):
    """Financial transaction types."""

    # Credits
    DEPOSIT = "deposit"
    REFUND = "refund"
    CREDIT_ADJUSTMENT = "credit_adjustment"

    # Debits
    DOMAIN_CREATE = "domain_create"
    DOMAIN_RENEW = "domain_renew"
    DOMAIN_TRANSFER = "domain_transfer"
    DOMAIN_RESTORE = "domain_restore"
    HOST_CREATE = "host_create"
    CONTACT_CREATE = "contact_create"
    DEBIT_ADJUSTMENT = "debit_adjustment"

    # Fees
    ANNUAL_FEE = "annual_fee"
    SETUP_FEE = "setup_fee"
    OTHER_FEE = "other_fee"


class InvoiceStatus(str, enum.Enum):
    """Invoice status."""

    DRAFT = "draft"
    PROFORMA = "proforma"
    ISSUED = "issued"
    PAID = "paid"
    PARTIALLY_PAID = "partially_paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"
    VOID = "void"


class FinancialTransaction(Base):
    """Financial transaction model."""

    __tablename__ = "financial_transactions"

    # Registrar
    registrar_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="RESTRICT"), nullable=False
    )

    # Transaction details
    transaction_type: Mapped[TransactionType] = mapped_column(
        Enum(TransactionType), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="MGA", nullable=False)

    # Balance tracking
    balance_before: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)

    # Reference
    reference: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Related object
    related_object_type: Mapped[str | None] = mapped_column(String(50), nullable=True)  # domain, host, contact
    related_object_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    related_object_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Invoice reference
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )

    # Metadata
    processed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    registrar: Mapped["Registrar"] = relationship(back_populates="transactions")
    invoice: Mapped["Invoice | None"] = relationship(back_populates="transactions")

    __table_args__ = (
        Index("ix_financial_transactions_registrar_id", "registrar_id"),
        Index("ix_financial_transactions_type", "transaction_type"),
        Index("ix_financial_transactions_created_at", "created_at"),
        Index("ix_financial_transactions_reference", "reference"),
    )

    @property
    def is_credit(self) -> bool:
        """Check if transaction is a credit (adds to balance)."""
        return self.transaction_type in [
            TransactionType.DEPOSIT,
            TransactionType.REFUND,
            TransactionType.CREDIT_ADJUSTMENT,
        ]

    @property
    def is_debit(self) -> bool:
        """Check if transaction is a debit (subtracts from balance)."""
        return not self.is_credit


class Invoice(Base):
    """Invoice model."""

    __tablename__ = "invoices"

    # Registrar
    registrar_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="RESTRICT"), nullable=False
    )

    # Invoice details
    invoice_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    status: Mapped[InvoiceStatus] = mapped_column(
        Enum(InvoiceStatus), default=InvoiceStatus.DRAFT, nullable=False
    )

    # Amounts
    subtotal: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0, nullable=False)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0, nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0, nullable=False)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(15, 2), default=0, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="MGA", nullable=False)

    # Dates
    issue_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Billing info (snapshot)
    billing_name: Mapped[str] = mapped_column(String(255), nullable=False)
    billing_address: Mapped[str] = mapped_column(Text, nullable=False)
    billing_email: Mapped[str] = mapped_column(String(255), nullable=False)
    tax_id: Mapped[str | None] = mapped_column(String(50), nullable=True)

    # Notes
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # PDF
    pdf_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Relationships
    registrar: Mapped["Registrar"] = relationship(back_populates="invoices")
    items: Mapped[list["InvoiceItem"]] = relationship(
        back_populates="invoice", cascade="all, delete-orphan"
    )
    transactions: Mapped[list["FinancialTransaction"]] = relationship(back_populates="invoice")

    __table_args__ = (
        Index("ix_invoices_registrar_id", "registrar_id"),
        Index("ix_invoices_status", "status"),
        Index("ix_invoices_invoice_number", "invoice_number"),
    )

    @property
    def balance_due(self) -> Decimal:
        return self.total - self.amount_paid

    @property
    def is_paid(self) -> bool:
        return self.amount_paid >= self.total


class InvoiceItem(Base):
    """Invoice line item model."""

    __tablename__ = "invoice_items"

    invoice_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False
    )

    # Item details
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)

    # Related object
    related_object_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    related_object_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # Relationships
    invoice: Mapped["Invoice"] = relationship(back_populates="items")

    __table_args__ = (
        Index("ix_invoice_items_invoice_id", "invoice_id"),
    )


class PriceGrid(Base):
    """Price grid model for per-registrar/per-TLD pricing."""

    __tablename__ = "price_grids"

    # Registrar (nullable for default pricing)
    registrar_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("registrars.id", ondelete="CASCADE"), nullable=True
    )

    # TLD
    tld: Mapped[str] = mapped_column(String(63), nullable=False)

    # Operation prices
    create_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    renew_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    transfer_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    restore_price: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)

    # Period pricing (per year)
    price_per_year: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Currency
    currency: Mapped[str] = mapped_column(String(3), default="MGA", nullable=False)

    # Validity
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Active flag
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    registrar: Mapped["Registrar | None"] = relationship(back_populates="price_grids")

    __table_args__ = (
        Index("ix_price_grids_registrar_tld", "registrar_id", "tld"),
        Index("ix_price_grids_tld", "tld"),
        Index("ix_price_grids_effective", "effective_from", "effective_to"),
    )
