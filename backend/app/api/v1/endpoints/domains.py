"""Domain management endpoints."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import ActiveUser, ClientIP, DbSession, SystemAdmin
from app.models.audit import AuditAction
from app.models.finance import TransactionType
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.schemas.domain import (
    DomainAvailability,
    DomainBulkCheck,
    DomainBulkCheckResponse,
    DomainCreate,
    DomainRenew,
    DomainRestore,
    DomainResponse,
    DomainStatusUpdate,
    DomainUpdate,
)
from app.services.audit_service import AuditService
from app.services.domain_service import DomainService
from app.services.finance_service import FinanceService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[DomainResponse])
async def list_domains(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
    tld: str | None = None,
    status: str | None = None,
    expiring_within_days: int | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List domains with filtering."""
    # Non-admin users can only see their registrar's domains
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin:
        if registrar_id and registrar_id != current_user.registrar_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view other registrar's domains",
            )
        registrar_id = current_user.registrar_id

    domain_service = DomainService(db)
    domains, total = await domain_service.list_domains(
        registrar_id=registrar_id,
        tld=tld,
        status=status,
        expiring_within_days=expiring_within_days,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_domain_to_response(d) for d in domains],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.get("/check/{domain_name}", response_model=DomainAvailability)
async def check_availability(
    domain_name: str,
    db: DbSession,
    current_user: ActiveUser,
    tld: str = Query(default="mg"),
):
    """Check domain availability."""
    domain_service = DomainService(db)
    return await domain_service.check_availability(domain_name, tld)


@router.post("/check/bulk", response_model=DomainBulkCheckResponse)
async def bulk_check_availability(
    bulk_data: DomainBulkCheck,
    db: DbSession,
    current_user: ActiveUser,
):
    """Check availability for multiple domains."""
    domain_service = DomainService(db)
    results = []

    for domain_str in bulk_data.domains:
        parts = domain_str.rsplit(".", 1)
        if len(parts) == 2:
            name, tld = parts
        else:
            name = domain_str
            tld = "mg"

        result = await domain_service.check_availability(name, tld)
        results.append(result)

    return DomainBulkCheckResponse(results=results)


@router.post("", response_model=DomainResponse, status_code=status.HTTP_201_CREATED)
async def create_domain(
    domain_data: DomainCreate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Create a new domain registration."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    # Check registrar balance and debit
    finance_service = FinanceService(db)
    price = await finance_service.get_operation_price(
        domain_data.tld, "create", current_user.registrar_id
    )
    price = price * domain_data.period  # Multiply by years

    domain_service = DomainService(db)

    try:
        domain = await domain_service.create(domain_data, current_user.registrar_id)

        # Debit registrar
        await finance_service.create_debit(
            registrar_id=current_user.registrar_id,
            amount=price,
            transaction_type=TransactionType.DOMAIN_CREATE,
            description=f"Domain registration: {domain.fqdn} ({domain_data.period} year(s))",
            related_object_type="domain",
            related_object_id=domain.id,
            related_object_name=domain.fqdn,
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.DOMAIN_CREATE,
        resource_type="domain",
        resource_id=domain.id,
        resource_name=domain.fqdn,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _domain_to_response(domain)


@router.get("/{domain_id}", response_model=DomainResponse)
async def get_domain(
    domain_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get domain by ID."""
    domain_service = DomainService(db)
    domain = await domain_service.get_by_id(domain_id)

    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin and domain.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's domain",
        )

    return _domain_to_response(domain, include_details=True)


@router.put("/{domain_id}", response_model=DomainResponse)
async def update_domain(
    domain_id: UUID,
    domain_data: DomainUpdate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Update a domain."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    domain_service = DomainService(db)

    try:
        domain = await domain_service.update(
            domain_id, domain_data, current_user.registrar_id
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.DOMAIN_UPDATE,
        resource_type="domain",
        resource_id=domain.id,
        resource_name=domain.fqdn,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _domain_to_response(domain, include_details=True)


@router.post("/{domain_id}/renew", response_model=DomainResponse)
async def renew_domain(
    domain_id: UUID,
    renew_data: DomainRenew,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Renew a domain."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    domain_service = DomainService(db)
    domain = await domain_service.get_by_id(domain_id)

    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")

    # Check and debit
    finance_service = FinanceService(db)
    price = await finance_service.get_operation_price(
        domain.tld, "renew", current_user.registrar_id
    )
    price = price * renew_data.period

    try:
        domain = await domain_service.renew(
            domain_id, renew_data, current_user.registrar_id
        )

        # Debit registrar
        await finance_service.create_debit(
            registrar_id=current_user.registrar_id,
            amount=price,
            transaction_type=TransactionType.DOMAIN_RENEW,
            description=f"Domain renewal: {domain.fqdn} ({renew_data.period} year(s))",
            related_object_type="domain",
            related_object_id=domain.id,
            related_object_name=domain.fqdn,
        )

    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.DOMAIN_RENEW,
        resource_type="domain",
        resource_id=domain.id,
        resource_name=domain.fqdn,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _domain_to_response(domain)


@router.delete("/{domain_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_domain(
    domain_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Delete (initiate deletion of) a domain."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    domain_service = DomainService(db)
    domain = await domain_service.get_by_id(domain_id)

    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")

    fqdn = domain.fqdn

    try:
        await domain_service.delete(domain_id, current_user.registrar_id)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.DOMAIN_DELETE,
        resource_type="domain",
        resource_id=domain_id,
        resource_name=fqdn,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )


@router.post("/{domain_id}/restore", response_model=DomainResponse)
async def restore_domain(
    domain_id: UUID,
    restore_data: DomainRestore,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Restore a domain from redemption grace period."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    domain_service = DomainService(db)
    domain = await domain_service.get_by_id(domain_id)

    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")

    # Check and debit restore fee
    finance_service = FinanceService(db)
    price = await finance_service.get_operation_price(
        domain.tld, "restore", current_user.registrar_id
    )

    try:
        domain = await domain_service.restore(
            domain_id, restore_data, current_user.registrar_id
        )

        # Debit registrar
        await finance_service.create_debit(
            registrar_id=current_user.registrar_id,
            amount=price,
            transaction_type=TransactionType.DOMAIN_RESTORE,
            description=f"Domain restore: {domain.fqdn}",
            related_object_type="domain",
            related_object_id=domain.id,
            related_object_name=domain.fqdn,
        )

    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.DOMAIN_RESTORE,
        resource_type="domain",
        resource_id=domain.id,
        resource_name=domain.fqdn,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _domain_to_response(domain)


@router.put("/{domain_id}/status", response_model=DomainResponse)
async def update_domain_status(
    domain_id: UUID,
    status_data: DomainStatusUpdate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Update domain statuses."""
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    registrar_id = current_user.registrar_id
    if not registrar_id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    domain_service = DomainService(db)

    try:
        domain = await domain_service.update_status(
            domain_id, status_data, registrar_id, is_admin=is_admin
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not domain:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Domain not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.DOMAIN_STATUS_CHANGE,
        resource_type="domain",
        resource_id=domain.id,
        resource_name=domain.fqdn,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=registrar_id,
        ip_address=client_ip,
        new_values={"statuses": domain.status_list},
    )

    return _domain_to_response(domain)


@router.post("/{domain_id}/authcode")
async def regenerate_auth_code(
    domain_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Regenerate domain authorization code."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    domain_service = DomainService(db)

    try:
        auth_code = await domain_service.regenerate_auth_code(
            domain_id, current_user.registrar_id
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return {"auth_code": auth_code}


def _domain_to_response(domain, include_details: bool = False) -> DomainResponse:
    """Convert Domain model to DomainResponse."""
    response = DomainResponse(
        id=domain.id,
        name=domain.name,
        tld=domain.tld,
        registrar_id=domain.registrar_id,
        registrar_name=domain.registrar.name if domain.registrar else None,
        statuses=domain.status_list,
        registration_date=domain.registration_date,
        expiration_date=domain.expiration_date,
        last_renewed_at=domain.last_renewed_at,
        last_transferred_at=domain.last_transferred_at,
        auto_renew=domain.auto_renew,
        whois_privacy=domain.whois_privacy,
        days_until_expiry=(domain.expiration_date - datetime.now(timezone.utc)).days,
        is_expired=domain.is_expired,
        is_in_redemption=domain.is_in_redemption,
        created_at=domain.created_at,
        updated_at=domain.updated_at,
    )

    if include_details:
        from app.schemas.domain import DomainContactResponse, DomainHostResponse, DnssecResponse

        response.contacts = [
            DomainContactResponse(
                contact_id=dc.contact_id,
                contact_type=dc.contact_type.value,
                handle=dc.contact.handle,
                name=dc.contact.name,
                email=dc.contact.email,
            )
            for dc in domain.contacts
        ]

        response.hosts = [
            DomainHostResponse(
                host_id=dh.host.id,
                hostname=dh.host.name,
                ipv4_addresses=dh.host.ipv4_list,
                ipv6_addresses=dh.host.ipv6_list,
            )
            for dh in sorted(domain.hosts, key=lambda h: h.sort_order)
        ]

        response.dnssec_records = [
            DnssecResponse(
                id=ds.id,
                key_tag=ds.key_tag,
                algorithm=ds.algorithm,
                algorithm_name=ds.algorithm_name,
                digest_type=ds.digest_type,
                digest_type_name=ds.digest_type_name,
                digest=ds.digest,
            )
            for ds in domain.dnssec_records
        ]

    return response
