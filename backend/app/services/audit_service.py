"""Audit logging service."""

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditAction, AuditLog, LoginLog


class AuditService:
    """Audit logging service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    # ==================== Audit Logs ====================

    async def log(
        self,
        action: AuditAction,
        resource_type: str,
        resource_id: UUID | None = None,
        resource_name: str | None = None,
        user_id: UUID | None = None,
        username: str | None = None,
        registrar_id: UUID | None = None,
        description: str | None = None,
        old_values: dict | None = None,
        new_values: dict | None = None,
        metadata: dict | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        success: bool = True,
        error_message: str | None = None,
    ) -> AuditLog:
        """Create an audit log entry."""
        audit_log = AuditLog(
            user_id=user_id,
            username=username,
            registrar_id=registrar_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            resource_name=resource_name,
            description=description,
            old_values=json.dumps(old_values, default=str) if old_values else None,
            new_values=json.dumps(new_values, default=str) if new_values else None,
            metadata=json.dumps(metadata, default=str) if metadata else None,
            ip_address=ip_address,
            user_agent=user_agent,
            success=success,
            error_message=error_message,
        )
        self.db.add(audit_log)
        await self.db.commit()
        return audit_log

    async def list_audit_logs(
        self,
        user_id: UUID | None = None,
        registrar_id: UUID | None = None,
        action: AuditAction | None = None,
        resource_type: str | None = None,
        resource_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        success: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditLog], int]:
        """List audit logs with filtering and pagination."""
        stmt = select(AuditLog)

        # Filters
        if user_id:
            stmt = stmt.where(AuditLog.user_id == user_id)
        if registrar_id:
            stmt = stmt.where(AuditLog.registrar_id == registrar_id)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type)
        if resource_id:
            stmt = stmt.where(AuditLog.resource_id == resource_id)
        if date_from:
            stmt = stmt.where(AuditLog.created_at >= date_from)
        if date_to:
            stmt = stmt.where(AuditLog.created_at <= date_to)
        if success is not None:
            stmt = stmt.where(AuditLog.success == success)

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(AuditLog.created_at.desc())

        result = await self.db.execute(stmt)
        logs = result.scalars().all()

        return list(logs), total or 0

    async def get_resource_history(
        self,
        resource_type: str,
        resource_id: UUID,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[AuditLog], int]:
        """Get audit history for a specific resource."""
        return await self.list_audit_logs(
            resource_type=resource_type,
            resource_id=resource_id,
            page=page,
            page_size=page_size,
        )

    # ==================== Login Logs ====================

    async def log_login(
        self,
        username: str,
        success: bool,
        ip_address: str,
        user_id: UUID | None = None,
        email: str | None = None,
        failure_reason: str | None = None,
        user_agent: str | None = None,
        country_code: str | None = None,
        totp_used: bool = False,
        totp_success: bool | None = None,
    ) -> LoginLog:
        """Log a login attempt."""
        login_log = LoginLog(
            user_id=user_id,
            username=username,
            email=email,
            success=success,
            failure_reason=failure_reason,
            ip_address=ip_address,
            user_agent=user_agent,
            country_code=country_code,
            totp_used=totp_used,
            totp_success=totp_success,
        )
        self.db.add(login_log)
        await self.db.commit()
        return login_log

    async def list_login_logs(
        self,
        user_id: UUID | None = None,
        username: str | None = None,
        ip_address: str | None = None,
        success: bool | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[LoginLog], int]:
        """List login logs with filtering and pagination."""
        stmt = select(LoginLog)

        # Filters
        if user_id:
            stmt = stmt.where(LoginLog.user_id == user_id)
        if username:
            stmt = stmt.where(LoginLog.username.ilike(f"%{username}%"))
        if ip_address:
            stmt = stmt.where(LoginLog.ip_address == ip_address)
        if success is not None:
            stmt = stmt.where(LoginLog.success == success)
        if date_from:
            stmt = stmt.where(LoginLog.created_at >= date_from)
        if date_to:
            stmt = stmt.where(LoginLog.created_at <= date_to)

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(LoginLog.created_at.desc())

        result = await self.db.execute(stmt)
        logs = result.scalars().all()

        return list(logs), total or 0

    async def get_failed_login_count(
        self,
        ip_address: str | None = None,
        username: str | None = None,
        minutes: int = 15,
    ) -> int:
        """Get count of failed login attempts in the last N minutes."""
        from datetime import timedelta, timezone

        cutoff = datetime.now(timezone.utc) - timedelta(minutes=minutes)
        stmt = select(func.count()).where(
            LoginLog.success == False,
            LoginLog.created_at >= cutoff,
        )

        if ip_address:
            stmt = stmt.where(LoginLog.ip_address == ip_address)
        if username:
            stmt = stmt.where(LoginLog.username == username)

        result = await self.db.scalar(stmt)
        return result or 0

    # ==================== Summary Reports ====================

    async def get_activity_summary(
        self,
        registrar_id: UUID | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
    ) -> dict[str, Any]:
        """Get activity summary for reporting."""
        stmt = select(
            AuditLog.action,
            func.count().label("count"),
        ).group_by(AuditLog.action)

        if registrar_id:
            stmt = stmt.where(AuditLog.registrar_id == registrar_id)
        if date_from:
            stmt = stmt.where(AuditLog.created_at >= date_from)
        if date_to:
            stmt = stmt.where(AuditLog.created_at <= date_to)

        result = await self.db.execute(stmt)
        rows = result.all()

        summary = {row.action.value: row.count for row in rows}
        return summary
