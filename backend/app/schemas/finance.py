"""Finance schemas."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import Field

from app.schemas.base import BaseSchema, IDSchema, TimestampSchema


class TransactionBase(BaseSchema):
    """Base transaction schema."""

    transaction_type: str
    amount: Decimal = Field(..., gt=0)
    description: str | None = None


class TransactionCreate(TransactionBase):
    """Transaction creation schema (admin only for deposits/adjustments)."""

    registrar_id: UUID
    reference: str | None = None  # Auto-generated if not provided
    notes: str | None = None


class TransactionResponse(TransactionBase, IDSchema, TimestampSchema):
    """Transaction response schema."""

    registrar_id: UUID
    registrar_name: str | None = None
    currency: str
    balance_before: Decimal
    balance_after: Decimal
    reference: str
    related_object_type: str | None = None
    related_object_id: UUID | None = None
    related_object_name: str | None = None
    invoice_id: UUID | None = None
    processed_by: UUID | None = None


class DepositRequest(BaseSchema):
    """Deposit request schema."""

    registrar_id: UUID
    amount: Decimal = Field(..., gt=0)
    reference: str = Field(..., min_length=4, max_length=100)
    notes: str | None = None


class InvoiceItemCreate(BaseSchema):
    """Invoice item creation schema."""

    description: str = Field(..., min_length=2, max_length=500)
    quantity: int = Field(default=1, ge=1)
    unit_price: Decimal = Field(..., ge=0)


class InvoiceBase(BaseSchema):
    """Base invoice schema."""

    billing_name: str = Field(..., min_length=2, max_length=255)
    billing_address: str
    billing_email: str
    tax_id: str | None = None
    notes: str | None = None


class InvoiceCreate(InvoiceBase):
    """Invoice creation schema."""

    registrar_id: UUID
    items: list[InvoiceItemCreate] = Field(..., min_length=1)
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100)
    due_date: datetime | None = None


class InvoiceUpdate(BaseSchema):
    """Invoice update schema."""

    status: str | None = Field(None, pattern="^(draft|proforma|issued|paid|cancelled|void)$")
    notes: str | None = None
    internal_notes: str | None = None
    due_date: datetime | None = None


class InvoiceItemResponse(BaseSchema, IDSchema):
    """Invoice item response schema."""

    description: str
    quantity: int
    unit_price: Decimal
    total: Decimal


class InvoiceResponse(InvoiceBase, IDSchema, TimestampSchema):
    """Invoice response schema."""

    registrar_id: UUID
    registrar_name: str | None = None
    invoice_number: str
    status: str
    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    total: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    currency: str
    issue_date: datetime | None = None
    due_date: datetime | None = None
    paid_date: datetime | None = None
    items: list[InvoiceItemResponse] | None = None


class PriceGridBase(BaseSchema):
    """Base price grid schema."""

    tld: str = Field(..., min_length=2, max_length=63)
    create_price: Decimal = Field(..., ge=0)
    renew_price: Decimal = Field(..., ge=0)
    transfer_price: Decimal = Field(..., ge=0)
    restore_price: Decimal = Field(..., ge=0)
    currency: str = Field(default="MGA", min_length=3, max_length=3)


class PriceGridCreate(PriceGridBase):
    """Price grid creation schema."""

    registrar_id: UUID | None = None  # None for default pricing
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class PriceGridUpdate(BaseSchema):
    """Price grid update schema."""

    create_price: Decimal | None = Field(None, ge=0)
    renew_price: Decimal | None = Field(None, ge=0)
    transfer_price: Decimal | None = Field(None, ge=0)
    restore_price: Decimal | None = Field(None, ge=0)
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_active: bool | None = None


class PriceGridResponse(PriceGridBase, IDSchema, TimestampSchema):
    """Price grid response schema."""

    registrar_id: UUID | None = None
    registrar_name: str | None = None
    effective_from: datetime
    effective_to: datetime | None = None
    is_active: bool


class BalanceResponse(BaseSchema):
    """Registrar balance response schema."""

    registrar_id: UUID
    registrar_name: str
    balance: Decimal
    credit_limit: Decimal
    available_balance: Decimal
    low_balance_threshold: Decimal
    currency: str
    is_low_balance: bool


class FinancialSummary(BaseSchema):
    """Financial summary schema."""

    registrar_id: UUID
    period_start: datetime
    period_end: datetime
    total_credits: Decimal
    total_debits: Decimal
    net_change: Decimal
    opening_balance: Decimal
    closing_balance: Decimal
    transaction_count: int
    currency: str
