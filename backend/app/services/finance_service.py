"""Finance and billing service."""

import secrets
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.finance import (
    FinancialTransaction,
    Invoice,
    InvoiceItem,
    InvoiceStatus,
    PriceGrid,
    TransactionType,
)
from app.models.registrar import Registrar
from app.schemas.finance import (
    DepositRequest,
    InvoiceCreate,
    InvoiceUpdate,
    PriceGridCreate,
    PriceGridUpdate,
)


class FinanceService:
    """Finance and billing service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ==================== Transactions ====================

    async def get_transaction_by_id(self, transaction_id: UUID) -> FinancialTransaction | None:
        """Get transaction by ID."""
        stmt = select(FinancialTransaction).where(
            FinancialTransaction.id == transaction_id
        ).options(selectinload(FinancialTransaction.registrar))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_transactions(
        self,
        registrar_id: UUID | None = None,
        transaction_type: TransactionType | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[FinancialTransaction], int]:
        """List transactions with filtering and pagination."""
        stmt = select(FinancialTransaction).options(
            selectinload(FinancialTransaction.registrar)
        )

        # Filters
        if registrar_id:
            stmt = stmt.where(FinancialTransaction.registrar_id == registrar_id)
        if transaction_type:
            stmt = stmt.where(FinancialTransaction.transaction_type == transaction_type)
        if date_from:
            stmt = stmt.where(FinancialTransaction.created_at >= date_from)
        if date_to:
            stmt = stmt.where(FinancialTransaction.created_at <= date_to)

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(FinancialTransaction.created_at.desc())

        result = await self.db.execute(stmt)
        transactions = result.scalars().all()

        return list(transactions), total or 0

    def _generate_reference(self, prefix: str = "TXN") -> str:
        """Generate a unique transaction reference."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        random_part = secrets.token_hex(4).upper()
        return f"{prefix}-{timestamp}-{random_part}"

    async def create_deposit(
        self,
        deposit_data: DepositRequest,
        processed_by: UUID | None = None,
    ) -> FinancialTransaction:
        """Create a deposit transaction."""
        # Get registrar
        stmt = select(Registrar).where(Registrar.id == deposit_data.registrar_id)
        result = await self.db.execute(stmt)
        registrar = result.scalar_one_or_none()

        if not registrar:
            raise ValueError("Registrar not found")

        balance_before = Decimal(str(registrar.balance))
        balance_after = balance_before + deposit_data.amount

        transaction = FinancialTransaction(
            registrar_id=registrar.id,
            transaction_type=TransactionType.DEPOSIT,
            amount=deposit_data.amount,
            currency=registrar.currency,
            balance_before=balance_before,
            balance_after=balance_after,
            reference=deposit_data.reference or self._generate_reference("DEP"),
            description=f"Deposit: {deposit_data.reference}",
            notes=deposit_data.notes,
            processed_by=processed_by,
        )

        # Update registrar balance
        registrar.balance = balance_after

        self.db.add(transaction)
        await self.db.commit()
        return await self.get_transaction_by_id(transaction.id)

    async def create_debit(
        self,
        registrar_id: UUID,
        amount: Decimal,
        transaction_type: TransactionType,
        description: str,
        related_object_type: str | None = None,
        related_object_id: UUID | None = None,
        related_object_name: str | None = None,
    ) -> FinancialTransaction:
        """Create a debit transaction (internal use for domain operations)."""
        # Get registrar
        stmt = select(Registrar).where(Registrar.id == registrar_id)
        result = await self.db.execute(stmt)
        registrar = result.scalar_one_or_none()

        if not registrar:
            raise ValueError("Registrar not found")

        balance_before = Decimal(str(registrar.balance))
        balance_after = balance_before - amount

        # Check if sufficient balance
        if balance_after + Decimal(str(registrar.credit_limit)) < 0:
            raise ValueError("Insufficient balance")

        transaction = FinancialTransaction(
            registrar_id=registrar.id,
            transaction_type=transaction_type,
            amount=amount,
            currency=registrar.currency,
            balance_before=balance_before,
            balance_after=balance_after,
            reference=self._generate_reference("DBT"),
            description=description,
            related_object_type=related_object_type,
            related_object_id=related_object_id,
            related_object_name=related_object_name,
        )

        # Update registrar balance
        registrar.balance = balance_after

        self.db.add(transaction)
        await self.db.commit()
        return transaction

    # ==================== Invoices ====================

    async def get_invoice_by_id(self, invoice_id: UUID) -> Invoice | None:
        """Get invoice by ID."""
        stmt = select(Invoice).where(Invoice.id == invoice_id).options(
            selectinload(Invoice.registrar),
            selectinload(Invoice.items),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_invoice_by_number(self, invoice_number: str) -> Invoice | None:
        """Get invoice by number."""
        stmt = select(Invoice).where(Invoice.invoice_number == invoice_number).options(
            selectinload(Invoice.registrar),
            selectinload(Invoice.items),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_invoices(
        self,
        registrar_id: UUID | None = None,
        status: InvoiceStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Invoice], int]:
        """List invoices with filtering and pagination."""
        stmt = select(Invoice).options(
            selectinload(Invoice.registrar),
        )

        # Filters
        if registrar_id:
            stmt = stmt.where(Invoice.registrar_id == registrar_id)
        if status:
            stmt = stmt.where(Invoice.status == status)

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(Invoice.created_at.desc())

        result = await self.db.execute(stmt)
        invoices = result.scalars().all()

        return list(invoices), total or 0

    def _generate_invoice_number(self) -> str:
        """Generate a unique invoice number."""
        year = datetime.now(timezone.utc).strftime("%Y")
        random_part = secrets.token_hex(4).upper()
        return f"INV-{year}-{random_part}"

    async def create_invoice(
        self,
        invoice_data: InvoiceCreate,
    ) -> Invoice:
        """Create a new invoice."""
        # Get registrar
        stmt = select(Registrar).where(Registrar.id == invoice_data.registrar_id)
        result = await self.db.execute(stmt)
        registrar = result.scalar_one_or_none()

        if not registrar:
            raise ValueError("Registrar not found")

        # Calculate totals
        subtotal = Decimal("0")
        for item in invoice_data.items:
            subtotal += item.unit_price * item.quantity

        tax_amount = subtotal * (invoice_data.tax_rate / 100)
        total = subtotal + tax_amount

        invoice = Invoice(
            registrar_id=registrar.id,
            invoice_number=self._generate_invoice_number(),
            status=InvoiceStatus.DRAFT,
            subtotal=subtotal,
            tax_rate=invoice_data.tax_rate,
            tax_amount=tax_amount,
            total=total,
            currency=registrar.currency,
            billing_name=invoice_data.billing_name,
            billing_address=invoice_data.billing_address,
            billing_email=invoice_data.billing_email,
            tax_id=invoice_data.tax_id,
            due_date=invoice_data.due_date,
            notes=invoice_data.notes,
        )
        self.db.add(invoice)
        await self.db.flush()

        # Add items
        for item_data in invoice_data.items:
            item = InvoiceItem(
                invoice_id=invoice.id,
                description=item_data.description,
                quantity=item_data.quantity,
                unit_price=item_data.unit_price,
                total=item_data.unit_price * item_data.quantity,
            )
            self.db.add(item)

        await self.db.commit()
        return await self.get_invoice_by_id(invoice.id)

    async def update_invoice(
        self,
        invoice_id: UUID,
        invoice_data: InvoiceUpdate,
    ) -> Invoice | None:
        """Update an invoice."""
        invoice = await self.get_invoice_by_id(invoice_id)
        if not invoice:
            return None

        # Can only update draft/proforma invoices
        if invoice.status not in [InvoiceStatus.DRAFT, InvoiceStatus.PROFORMA]:
            if invoice_data.status and invoice_data.status != invoice.status.value:
                # Allow status changes
                pass
            else:
                raise ValueError("Cannot update issued invoice")

        update_data = invoice_data.model_dump(exclude_unset=True)

        if "status" in update_data:
            new_status = InvoiceStatus(update_data["status"])
            invoice.status = new_status

            if new_status == InvoiceStatus.ISSUED:
                invoice.issue_date = datetime.now(timezone.utc)
            elif new_status == InvoiceStatus.PAID:
                invoice.paid_date = datetime.now(timezone.utc)
                invoice.amount_paid = invoice.total

        for field, value in update_data.items():
            if field != "status":
                setattr(invoice, field, value)

        await self.db.commit()
        return await self.get_invoice_by_id(invoice_id)

    # ==================== Price Grids ====================

    async def get_price_grid(
        self,
        tld: str,
        registrar_id: UUID | None = None,
    ) -> PriceGrid | None:
        """Get price grid for TLD, optionally for specific registrar."""
        # First try registrar-specific pricing
        if registrar_id:
            stmt = select(PriceGrid).where(
                PriceGrid.tld == tld.lower(),
                PriceGrid.registrar_id == registrar_id,
                PriceGrid.is_active == True,
            )
            result = await self.db.execute(stmt)
            price_grid = result.scalar_one_or_none()
            if price_grid:
                return price_grid

        # Fall back to default pricing
        stmt = select(PriceGrid).where(
            PriceGrid.tld == tld.lower(),
            PriceGrid.registrar_id.is_(None),
            PriceGrid.is_active == True,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_price_grids(
        self,
        tld: str | None = None,
        registrar_id: UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[PriceGrid], int]:
        """List price grids."""
        stmt = select(PriceGrid).options(
            selectinload(PriceGrid.registrar)
        )

        if tld:
            stmt = stmt.where(PriceGrid.tld == tld.lower())
        if registrar_id:
            stmt = stmt.where(PriceGrid.registrar_id == registrar_id)

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(PriceGrid.tld)

        result = await self.db.execute(stmt)
        grids = result.scalars().all()

        return list(grids), total or 0

    async def create_price_grid(
        self,
        price_data: PriceGridCreate,
    ) -> PriceGrid:
        """Create a new price grid."""
        price_grid = PriceGrid(
            registrar_id=price_data.registrar_id,
            tld=price_data.tld.lower(),
            create_price=price_data.create_price,
            renew_price=price_data.renew_price,
            transfer_price=price_data.transfer_price,
            restore_price=price_data.restore_price,
            currency=price_data.currency,
            effective_from=price_data.effective_from or datetime.now(timezone.utc),
            effective_to=price_data.effective_to,
        )
        self.db.add(price_grid)
        await self.db.commit()
        await self.db.refresh(price_grid)
        return price_grid

    async def get_operation_price(
        self,
        tld: str,
        operation: str,  # create, renew, transfer, restore
        registrar_id: UUID | None = None,
    ) -> Decimal:
        """Get price for a specific operation."""
        price_grid = await self.get_price_grid(tld, registrar_id)
        if not price_grid:
            raise ValueError(f"No pricing found for TLD: {tld}")

        price_map = {
            "create": price_grid.create_price,
            "renew": price_grid.renew_price,
            "transfer": price_grid.transfer_price,
            "restore": price_grid.restore_price,
        }

        if operation not in price_map:
            raise ValueError(f"Unknown operation: {operation}")

        return Decimal(str(price_map[operation]))
