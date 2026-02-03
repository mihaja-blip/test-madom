"""Host (nameserver) management endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import ActiveUser, ClientIP, DbSession
from app.models.audit import AuditAction
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.schemas.host import HostCreate, HostResponse, HostStatusUpdate, HostUpdate
from app.services.audit_service import AuditService
from app.services.host_service import HostService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[HostResponse])
async def list_hosts(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List hosts with filtering."""
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin:
        if registrar_id and registrar_id != current_user.registrar_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view other registrar's hosts",
            )
        registrar_id = current_user.registrar_id

    host_service = HostService(db)
    hosts, total = await host_service.list_hosts(
        registrar_id=registrar_id,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_host_to_response(h) for h in hosts],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=HostResponse, status_code=status.HTTP_201_CREATED)
async def create_host(
    host_data: HostCreate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Create a new host (nameserver)."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    host_service = HostService(db)

    # Get managed TLDs for glue record detection
    # In production, this would come from a system config
    managed_tlds = ["mg", "gov.mg", "com.mg", "net.mg", "org.mg"]

    try:
        host = await host_service.create(
            host_data, current_user.registrar_id, managed_tlds
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.HOST_CREATE,
        resource_type="host",
        resource_id=host.id,
        resource_name=host.name,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _host_to_response(host)


@router.get("/{host_id}", response_model=HostResponse)
async def get_host(
    host_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get host by ID."""
    host_service = HostService(db)
    host = await host_service.get_by_id(host_id)

    if not host:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Host not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin and host.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's host",
        )

    return _host_to_response(host)


@router.get("/name/{hostname}", response_model=HostResponse)
async def get_host_by_name(
    hostname: str,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get host by hostname."""
    host_service = HostService(db)
    host = await host_service.get_by_name(hostname)

    if not host:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Host not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin and host.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's host",
        )

    return _host_to_response(host)


@router.put("/{host_id}", response_model=HostResponse)
async def update_host(
    host_id: UUID,
    host_data: HostUpdate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Update a host."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    host_service = HostService(db)

    try:
        host = await host_service.update(host_id, host_data, current_user.registrar_id)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not host:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Host not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.HOST_UPDATE,
        resource_type="host",
        resource_id=host.id,
        resource_name=host.name,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _host_to_response(host)


@router.delete("/{host_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_host(
    host_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Delete a host."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    host_service = HostService(db)
    host = await host_service.get_by_id(host_id)

    if not host:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Host not found")

    hostname = host.name

    try:
        await host_service.delete(host_id, current_user.registrar_id)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.HOST_DELETE,
        resource_type="host",
        resource_id=host_id,
        resource_name=hostname,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )


def _host_to_response(host) -> HostResponse:
    """Convert Host model to HostResponse."""
    return HostResponse(
        id=host.id,
        name=host.name,
        registrar_id=host.registrar_id,
        registrar_name=host.registrar.name if host.registrar else None,
        statuses=host.status_list,
        ipv4_addresses=host.ipv4_list,
        ipv6_addresses=host.ipv6_list,
        is_glue=host.is_glue,
        parent_domain=host.parent_domain,
        linked_domains_count=len(host.domain_associations) if host.domain_associations else 0,
        created_at=host.created_at,
        updated_at=host.updated_at,
    )
