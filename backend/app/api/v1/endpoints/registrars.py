"""Registrar management endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import ActiveUser, ClientIP, DbSession, SystemAdmin
from app.models.audit import AuditAction
from app.models.registrar import RegistrarStatus
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.schemas.registrar import (
    RegistrarAPIKeyGenerate,
    RegistrarCreate,
    RegistrarEPPCredentials,
    RegistrarResponse,
    RegistrarStatusUpdate,
    RegistrarUpdate,
)
from app.services.audit_service import AuditService
from app.services.registrar_service import RegistrarService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[RegistrarResponse])
async def list_registrars(
    db: DbSession,
    current_user: SystemAdmin,
    status: RegistrarStatus | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List registrars (admin only)."""
    registrar_service = RegistrarService(db)
    registrars, total = await registrar_service.list_registrars(
        status=status,
        search=search,
        page=page,
        page_size=page_size,
    )

    # Get statistics for each registrar
    responses = []
    for r in registrars:
        stats = await registrar_service.get_statistics(r.id)
        responses.append(_registrar_to_response(r, stats))

    return PaginatedResponse(
        items=responses,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=RegistrarResponse, status_code=status.HTTP_201_CREATED)
async def create_registrar(
    registrar_data: RegistrarCreate,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Create a new registrar (admin only)."""
    registrar_service = RegistrarService(db)

    try:
        registrar = await registrar_service.create(registrar_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_CREATE,
        resource_type="registrar",
        resource_id=registrar.id,
        resource_name=registrar.name,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _registrar_to_response(registrar)


@router.get("/{registrar_id}", response_model=RegistrarResponse)
async def get_registrar(
    registrar_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get registrar by ID."""
    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin and registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar",
        )

    registrar_service = RegistrarService(db)
    registrar = await registrar_service.get_by_id(registrar_id)

    if not registrar:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    stats = await registrar_service.get_statistics(registrar_id)
    return _registrar_to_response(registrar, stats)


@router.put("/{registrar_id}", response_model=RegistrarResponse)
async def update_registrar(
    registrar_id: UUID,
    registrar_data: RegistrarUpdate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Update a registrar."""
    # Check access - admins can update any, registrar admins can update their own
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    is_registrar_admin = any(
        ur.role.role_type == RoleType.REGISTRAR_ADMIN for ur in current_user.roles
    )

    if not is_admin and not (is_registrar_admin and registrar_id == current_user.registrar_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot update this registrar",
        )

    # Non-system-admins cannot update financial fields
    if not is_admin:
        if registrar_data.credit_limit is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify credit limit",
            )

    registrar_service = RegistrarService(db)
    registrar = await registrar_service.update(registrar_id, registrar_data)

    if not registrar:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_UPDATE,
        resource_type="registrar",
        resource_id=registrar.id,
        resource_name=registrar.name,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=registrar_id,
        ip_address=client_ip,
    )

    return _registrar_to_response(registrar)


@router.post("/{registrar_id}/activate", response_model=RegistrarResponse)
async def activate_registrar(
    registrar_id: UUID,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Activate a registrar (admin only)."""
    registrar_service = RegistrarService(db)
    registrar = await registrar_service.activate(registrar_id)

    if not registrar:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_ACTIVATE,
        resource_type="registrar",
        resource_id=registrar.id,
        resource_name=registrar.name,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _registrar_to_response(registrar)


@router.post("/{registrar_id}/suspend", response_model=RegistrarResponse)
async def suspend_registrar(
    registrar_id: UUID,
    status_data: RegistrarStatusUpdate,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Suspend a registrar (admin only)."""
    registrar_service = RegistrarService(db)
    registrar = await registrar_service.suspend(registrar_id, status_data.reason)

    if not registrar:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_SUSPEND,
        resource_type="registrar",
        resource_id=registrar.id,
        resource_name=registrar.name,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        description=status_data.reason,
    )

    return _registrar_to_response(registrar)


@router.post("/{registrar_id}/terminate", response_model=RegistrarResponse)
async def terminate_registrar(
    registrar_id: UUID,
    status_data: RegistrarStatusUpdate,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Terminate a registrar (admin only)."""
    registrar_service = RegistrarService(db)
    registrar = await registrar_service.terminate(registrar_id, status_data.reason)

    if not registrar:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_TERMINATE,
        resource_type="registrar",
        resource_id=registrar.id,
        resource_name=registrar.name,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        description=status_data.reason,
    )

    return _registrar_to_response(registrar)


@router.get("/{registrar_id}/balance")
async def get_balance(
    registrar_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get registrar balance."""
    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type in [RoleType.SYSTEM_ADMIN, RoleType.FINANCE_ADMIN]
        for ur in current_user.roles
    )

    if not is_admin and registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's balance",
        )

    registrar_service = RegistrarService(db)
    try:
        return await registrar_service.get_balance(registrar_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/{registrar_id}/api-key", response_model=RegistrarAPIKeyGenerate)
async def generate_api_key(
    registrar_id: UUID,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Generate new API key for registrar (admin only)."""
    registrar_service = RegistrarService(db)
    result = await registrar_service.generate_api_key(registrar_id)

    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    api_key, prefix = result

    # Log the action (don't log the actual key)
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_UPDATE,
        resource_type="registrar",
        resource_id=registrar_id,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        description="API key regenerated",
    )

    return RegistrarAPIKeyGenerate(
        api_key=api_key,
        api_key_prefix=prefix,
    )


@router.post("/{registrar_id}/epp-credentials")
async def set_epp_credentials(
    registrar_id: UUID,
    credentials: RegistrarEPPCredentials,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Set EPP credentials for registrar (admin only)."""
    registrar_service = RegistrarService(db)
    success = await registrar_service.set_epp_credentials(
        registrar_id,
        credentials.epp_username,
        credentials.epp_password,
    )

    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.REGISTRAR_UPDATE,
        resource_type="registrar",
        resource_id=registrar_id,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        description="EPP credentials updated",
    )

    return {"message": "EPP credentials updated"}


@router.put("/{registrar_id}/allowed-ips")
async def update_allowed_ips(
    registrar_id: UUID,
    ips: list[str],
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Update allowed IPs for registrar (admin only)."""
    registrar_service = RegistrarService(db)
    success = await registrar_service.update_allowed_ips(registrar_id, ips)

    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registrar not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.IP_WHITELIST_ADD,
        resource_type="registrar",
        resource_id=registrar_id,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        new_values={"ips": ips},
    )

    return {"message": "Allowed IPs updated"}


def _registrar_to_response(registrar, stats: dict | None = None) -> RegistrarResponse:
    """Convert Registrar model to RegistrarResponse."""
    return RegistrarResponse(
        id=registrar.id,
        name=registrar.name,
        code=registrar.code,
        status=registrar.status.value,
        organization=registrar.organization,
        address=registrar.address,
        city=registrar.city,
        country_code=registrar.country_code,
        postal_code=registrar.postal_code,
        email=registrar.email,
        phone=registrar.phone,
        fax=registrar.fax,
        website=registrar.website,
        tech_email=registrar.tech_email,
        tech_phone=registrar.tech_phone,
        abuse_email=registrar.abuse_email,
        abuse_phone=registrar.abuse_phone,
        billing_email=registrar.billing_email,
        billing_contact=registrar.billing_contact,
        tax_id=registrar.tax_id,
        balance=registrar.balance,
        credit_limit=registrar.credit_limit,
        low_balance_threshold=registrar.low_balance_threshold,
        currency=registrar.currency,
        activated_at=registrar.activated_at,
        suspended_at=registrar.suspended_at,
        domain_count=stats.get("domain_count") if stats else None,
        contact_count=stats.get("contact_count") if stats else None,
        host_count=stats.get("host_count") if stats else None,
        created_at=registrar.created_at,
        updated_at=registrar.updated_at,
    )
