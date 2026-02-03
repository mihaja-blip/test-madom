"""Reports and audit endpoints."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import ActiveUser, DbSession, SystemAdmin
from app.models.audit import AuditAction
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.services.audit_service import AuditService

router = APIRouter()


@router.get("/audit-logs")
async def list_audit_logs(
    db: DbSession,
    current_user: SystemAdmin,
    user_id: UUID | None = None,
    registrar_id: UUID | None = None,
    action: AuditAction | None = None,
    resource_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    success: bool | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """List audit logs (admin only)."""
    audit_service = AuditService(db)
    logs, total = await audit_service.list_audit_logs(
        user_id=user_id,
        registrar_id=registrar_id,
        action=action,
        resource_type=resource_type,
        date_from=date_from,
        date_to=date_to,
        success=success,
        page=page,
        page_size=page_size,
    )

    return {
        "items": [
            {
                "id": str(log.id),
                "user_id": str(log.user_id) if log.user_id else None,
                "username": log.username,
                "registrar_id": str(log.registrar_id) if log.registrar_id else None,
                "action": log.action.value,
                "resource_type": log.resource_type,
                "resource_id": str(log.resource_id) if log.resource_id else None,
                "resource_name": log.resource_name,
                "description": log.description,
                "ip_address": log.ip_address,
                "success": log.success,
                "error_message": log.error_message,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


@router.get("/login-logs")
async def list_login_logs(
    db: DbSession,
    current_user: SystemAdmin,
    user_id: UUID | None = None,
    username: str | None = None,
    ip_address: str | None = None,
    success: bool | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """List login logs (admin only)."""
    audit_service = AuditService(db)
    logs, total = await audit_service.list_login_logs(
        user_id=user_id,
        username=username,
        ip_address=ip_address,
        success=success,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )

    return {
        "items": [
            {
                "id": str(log.id),
                "user_id": str(log.user_id) if log.user_id else None,
                "username": log.username,
                "email": log.email,
                "success": log.success,
                "failure_reason": log.failure_reason,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent,
                "country_code": log.country_code,
                "totp_used": log.totp_used,
                "totp_success": log.totp_success,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


@router.get("/activity-summary")
async def get_activity_summary(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
):
    """Get activity summary."""
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin:
        registrar_id = current_user.registrar_id

    audit_service = AuditService(db)
    summary = await audit_service.get_activity_summary(
        registrar_id=registrar_id,
        date_from=date_from,
        date_to=date_to,
    )

    return summary


@router.get("/resource/{resource_type}/{resource_id}/history")
async def get_resource_history(
    resource_type: str,
    resource_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """Get audit history for a specific resource."""
    audit_service = AuditService(db)
    logs, total = await audit_service.get_resource_history(
        resource_type=resource_type,
        resource_id=resource_id,
        page=page,
        page_size=page_size,
    )

    return {
        "items": [
            {
                "id": str(log.id),
                "user_id": str(log.user_id) if log.user_id else None,
                "username": log.username,
                "action": log.action.value,
                "description": log.description,
                "old_values": log.old_values,
                "new_values": log.new_values,
                "ip_address": log.ip_address,
                "success": log.success,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }


@router.get("/registrar-stats")
async def get_registrar_statistics(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
):
    """Get registrar statistics summary."""
    from sqlalchemy import func, select
    from app.models.domain import Domain
    from app.models.contact import Contact
    from app.models.host import Host

    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin:
        registrar_id = current_user.registrar_id

    # Build stats
    domain_stmt = select(func.count()).select_from(Domain)
    contact_stmt = select(func.count()).select_from(Contact)
    host_stmt = select(func.count()).select_from(Host)

    if registrar_id:
        domain_stmt = domain_stmt.where(Domain.registrar_id == registrar_id)
        contact_stmt = contact_stmt.where(Contact.registrar_id == registrar_id)
        host_stmt = host_stmt.where(Host.registrar_id == registrar_id)

    domain_count = await db.scalar(domain_stmt)
    contact_count = await db.scalar(contact_stmt)
    host_count = await db.scalar(host_stmt)

    # Expiring domains (next 30 days)
    from datetime import timedelta, timezone
    expiry_cutoff = datetime.now(timezone.utc) + timedelta(days=30)
    expiring_stmt = select(func.count()).select_from(Domain).where(
        Domain.expiration_date <= expiry_cutoff,
        Domain.deleted_at.is_(None),
    )
    if registrar_id:
        expiring_stmt = expiring_stmt.where(Domain.registrar_id == registrar_id)
    expiring_count = await db.scalar(expiring_stmt)

    return {
        "total_domains": domain_count or 0,
        "total_contacts": contact_count or 0,
        "total_hosts": host_count or 0,
        "expiring_domains_30d": expiring_count or 0,
    }
