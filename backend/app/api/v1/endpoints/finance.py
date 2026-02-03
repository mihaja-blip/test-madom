"""Finance and billing endpoints."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import ActiveUser, ClientIP, DbSession, FinanceAdmin
from app.models.audit import AuditAction
from app.models.finance import InvoiceStatus, TransactionType
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.schemas.finance import (
    DepositRequest,
    InvoiceCreate,
    InvoiceResponse,
    InvoiceUpdate,
    PriceGridCreate,
    PriceGridResponse,
    PriceGridUpdate,
    TransactionResponse,
)
from app.services.audit_service import AuditService
from app.services.finance_service import FinanceService

router = APIRouter()


# ==================== Transactions ====================


@router.get("/transactions", response_model=PaginatedResponse[TransactionResponse])
async def list_transactions(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
    transaction_type: TransactionType | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List financial transactions."""
    is_admin = current_user.is_superuser or any(
        ur.role.role_type in [RoleType.SYSTEM_ADMIN, RoleType.FINANCE_ADMIN]
        for ur in current_user.roles
    )

    if not is_admin:
        if registrar_id and registrar_id != current_user.registrar_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view other registrar's transactions",
            )
        registrar_id = current_user.registrar_id

    finance_service = FinanceService(db)
    transactions, total = await finance_service.list_transactions(
        registrar_id=registrar_id,
        transaction_type=transaction_type,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_transaction_to_response(t) for t in transactions],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("/deposits", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_deposit(
    deposit_data: DepositRequest,
    db: DbSession,
    current_user: FinanceAdmin,
    client_ip: ClientIP,
):
    """Create a deposit transaction (finance admin only)."""
    finance_service = FinanceService(db)

    try:
        transaction = await finance_service.create_deposit(
            deposit_data, processed_by=current_user.id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.TRANSACTION_CREATE,
        resource_type="transaction",
        resource_id=transaction.id,
        resource_name=transaction.reference,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=deposit_data.registrar_id,
        ip_address=client_ip,
        new_values={"amount": str(deposit_data.amount), "reference": deposit_data.reference},
    )

    return _transaction_to_response(transaction)


@router.get("/transactions/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get transaction by ID."""
    finance_service = FinanceService(db)
    transaction = await finance_service.get_transaction_by_id(transaction_id)

    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type in [RoleType.SYSTEM_ADMIN, RoleType.FINANCE_ADMIN]
        for ur in current_user.roles
    )

    if not is_admin and transaction.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's transaction",
        )

    return _transaction_to_response(transaction)


# ==================== Invoices ====================


@router.get("/invoices", response_model=PaginatedResponse[InvoiceResponse])
async def list_invoices(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
    status: InvoiceStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List invoices."""
    is_admin = current_user.is_superuser or any(
        ur.role.role_type in [RoleType.SYSTEM_ADMIN, RoleType.FINANCE_ADMIN]
        for ur in current_user.roles
    )

    if not is_admin:
        if registrar_id and registrar_id != current_user.registrar_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view other registrar's invoices",
            )
        registrar_id = current_user.registrar_id

    finance_service = FinanceService(db)
    invoices, total = await finance_service.list_invoices(
        registrar_id=registrar_id,
        status=status,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_invoice_to_response(i) for i in invoices],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("/invoices", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
async def create_invoice(
    invoice_data: InvoiceCreate,
    db: DbSession,
    current_user: FinanceAdmin,
    client_ip: ClientIP,
):
    """Create an invoice (finance admin only)."""
    finance_service = FinanceService(db)

    try:
        invoice = await finance_service.create_invoice(invoice_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.INVOICE_CREATE,
        resource_type="invoice",
        resource_id=invoice.id,
        resource_name=invoice.invoice_number,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=invoice_data.registrar_id,
        ip_address=client_ip,
    )

    return _invoice_to_response(invoice)


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get invoice by ID."""
    finance_service = FinanceService(db)
    invoice = await finance_service.get_invoice_by_id(invoice_id)

    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type in [RoleType.SYSTEM_ADMIN, RoleType.FINANCE_ADMIN]
        for ur in current_user.roles
    )

    if not is_admin and invoice.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's invoice",
        )

    return _invoice_to_response(invoice, include_items=True)


@router.put("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def update_invoice(
    invoice_id: UUID,
    invoice_data: InvoiceUpdate,
    db: DbSession,
    current_user: FinanceAdmin,
    client_ip: ClientIP,
):
    """Update an invoice (finance admin only)."""
    finance_service = FinanceService(db)

    try:
        invoice = await finance_service.update_invoice(invoice_id, invoice_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not invoice:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.INVOICE_UPDATE,
        resource_type="invoice",
        resource_id=invoice.id,
        resource_name=invoice.invoice_number,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=invoice.registrar_id,
        ip_address=client_ip,
    )

    return _invoice_to_response(invoice, include_items=True)


# ==================== Price Grids ====================


@router.get("/prices", response_model=PaginatedResponse[PriceGridResponse])
async def list_price_grids(
    db: DbSession,
    current_user: ActiveUser,
    tld: str | None = None,
    registrar_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List price grids."""
    finance_service = FinanceService(db)
    grids, total = await finance_service.list_price_grids(
        tld=tld,
        registrar_id=registrar_id,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_price_grid_to_response(g) for g in grids],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.get("/prices/{tld}")
async def get_prices_for_tld(
    tld: str,
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
):
    """Get prices for a specific TLD."""
    # Use registrar_id from current user if not admin
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin:
        registrar_id = current_user.registrar_id

    finance_service = FinanceService(db)
    price_grid = await finance_service.get_price_grid(tld, registrar_id)

    if not price_grid:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No pricing found for TLD: {tld}",
        )

    return _price_grid_to_response(price_grid)


@router.post("/prices", response_model=PriceGridResponse, status_code=status.HTTP_201_CREATED)
async def create_price_grid(
    price_data: PriceGridCreate,
    db: DbSession,
    current_user: FinanceAdmin,
    client_ip: ClientIP,
):
    """Create a price grid (finance admin only)."""
    finance_service = FinanceService(db)
    price_grid = await finance_service.create_price_grid(price_data)

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.PRICE_GRID_UPDATE,
        resource_type="price_grid",
        resource_id=price_grid.id,
        resource_name=price_grid.tld,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _price_grid_to_response(price_grid)


# ==================== Helper Functions ====================


def _transaction_to_response(transaction) -> TransactionResponse:
    """Convert FinancialTransaction model to TransactionResponse."""
    return TransactionResponse(
        id=transaction.id,
        registrar_id=transaction.registrar_id,
        registrar_name=transaction.registrar.name if transaction.registrar else None,
        transaction_type=transaction.transaction_type.value,
        amount=transaction.amount,
        currency=transaction.currency,
        balance_before=transaction.balance_before,
        balance_after=transaction.balance_after,
        reference=transaction.reference,
        description=transaction.description,
        related_object_type=transaction.related_object_type,
        related_object_id=transaction.related_object_id,
        related_object_name=transaction.related_object_name,
        invoice_id=transaction.invoice_id,
        processed_by=transaction.processed_by,
        created_at=transaction.created_at,
        updated_at=transaction.updated_at,
    )


def _invoice_to_response(invoice, include_items: bool = False) -> InvoiceResponse:
    """Convert Invoice model to InvoiceResponse."""
    from app.schemas.finance import InvoiceItemResponse

    response = InvoiceResponse(
        id=invoice.id,
        registrar_id=invoice.registrar_id,
        registrar_name=invoice.registrar.name if invoice.registrar else None,
        invoice_number=invoice.invoice_number,
        status=invoice.status.value,
        subtotal=invoice.subtotal,
        tax_rate=invoice.tax_rate,
        tax_amount=invoice.tax_amount,
        total=invoice.total,
        amount_paid=invoice.amount_paid,
        balance_due=invoice.balance_due,
        currency=invoice.currency,
        billing_name=invoice.billing_name,
        billing_address=invoice.billing_address,
        billing_email=invoice.billing_email,
        tax_id=invoice.tax_id,
        notes=invoice.notes,
        issue_date=invoice.issue_date,
        due_date=invoice.due_date,
        paid_date=invoice.paid_date,
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
    )

    if include_items and invoice.items:
        response.items = [
            InvoiceItemResponse(
                id=item.id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                total=item.total,
            )
            for item in invoice.items
        ]

    return response


def _price_grid_to_response(price_grid) -> PriceGridResponse:
    """Convert PriceGrid model to PriceGridResponse."""
    return PriceGridResponse(
        id=price_grid.id,
        registrar_id=price_grid.registrar_id,
        registrar_name=price_grid.registrar.name if price_grid.registrar else None,
        tld=price_grid.tld,
        create_price=price_grid.create_price,
        renew_price=price_grid.renew_price,
        transfer_price=price_grid.transfer_price,
        restore_price=price_grid.restore_price,
        currency=price_grid.currency,
        effective_from=price_grid.effective_from,
        effective_to=price_grid.effective_to,
        is_active=price_grid.is_active,
        created_at=price_grid.created_at,
        updated_at=price_grid.updated_at,
    )
