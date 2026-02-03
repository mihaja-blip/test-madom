"""Audit and logging models."""

import enum
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import INET, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.user import User


class AuditAction(str, enum.Enum):
    """Audit log action types."""

    # Auth
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    PASSWORD_CHANGE = "password_change"
    PASSWORD_RESET = "password_reset"
    TOTP_ENABLE = "totp_enable"
    TOTP_DISABLE = "totp_disable"

    # User management
    USER_CREATE = "user_create"
    USER_UPDATE = "user_update"
    USER_DELETE = "user_delete"
    USER_SUSPEND = "user_suspend"
    USER_ACTIVATE = "user_activate"
    ROLE_ASSIGN = "role_assign"
    ROLE_REVOKE = "role_revoke"

    # Registrar management
    REGISTRAR_CREATE = "registrar_create"
    REGISTRAR_UPDATE = "registrar_update"
    REGISTRAR_SUSPEND = "registrar_suspend"
    REGISTRAR_ACTIVATE = "registrar_activate"
    REGISTRAR_TERMINATE = "registrar_terminate"

    # Domain operations
    DOMAIN_CREATE = "domain_create"
    DOMAIN_UPDATE = "domain_update"
    DOMAIN_RENEW = "domain_renew"
    DOMAIN_DELETE = "domain_delete"
    DOMAIN_TRANSFER_REQUEST = "domain_transfer_request"
    DOMAIN_TRANSFER_APPROVE = "domain_transfer_approve"
    DOMAIN_TRANSFER_REJECT = "domain_transfer_reject"
    DOMAIN_TRANSFER_CANCEL = "domain_transfer_cancel"
    DOMAIN_RESTORE = "domain_restore"
    DOMAIN_STATUS_CHANGE = "domain_status_change"

    # Contact operations
    CONTACT_CREATE = "contact_create"
    CONTACT_UPDATE = "contact_update"
    CONTACT_DELETE = "contact_delete"

    # Host operations
    HOST_CREATE = "host_create"
    HOST_UPDATE = "host_update"
    HOST_DELETE = "host_delete"

    # DNSSEC
    DNSSEC_ADD = "dnssec_add"
    DNSSEC_REMOVE = "dnssec_remove"

    # Financial
    TRANSACTION_CREATE = "transaction_create"
    INVOICE_CREATE = "invoice_create"
    INVOICE_UPDATE = "invoice_update"
    PRICE_GRID_UPDATE = "price_grid_update"

    # System
    SETTING_UPDATE = "setting_update"
    IP_WHITELIST_ADD = "ip_whitelist_add"
    IP_WHITELIST_REMOVE = "ip_whitelist_remove"
    RESERVED_DOMAIN_ADD = "reserved_domain_add"
    RESERVED_DOMAIN_REMOVE = "reserved_domain_remove"

    # DNS
    ZONE_GENERATE = "zone_generate"
    ZONE_PUBLISH = "zone_publish"


class AuditLog(Base):
    """Audit log model for tracking all system changes."""

    __tablename__ = "audit_logs"

    # Who
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registrar_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    # What
    action: Mapped[AuditAction] = mapped_column(Enum(AuditAction), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    resource_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Details
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    old_values: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    new_values: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    metadata: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON

    # Where
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Result
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    user: Mapped["User | None"] = relationship(back_populates="audit_logs")

    __table_args__ = (
        Index("ix_audit_logs_user_id", "user_id"),
        Index("ix_audit_logs_action", "action"),
        Index("ix_audit_logs_resource", "resource_type", "resource_id"),
        Index("ix_audit_logs_created_at", "created_at"),
        Index("ix_audit_logs_registrar_id", "registrar_id"),
    )


class LoginLog(Base):
    """Login attempt log model."""

    __tablename__ = "login_logs"

    # User
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    username: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Result
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Client info
    ip_address: Mapped[str] = mapped_column(INET, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(Text, nullable=True)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)

    # 2FA
    totp_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    totp_success: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    # Relationships
    user: Mapped["User | None"] = relationship(back_populates="login_logs")

    __table_args__ = (
        Index("ix_login_logs_user_id", "user_id"),
        Index("ix_login_logs_ip_address", "ip_address"),
        Index("ix_login_logs_created_at", "created_at"),
        Index("ix_login_logs_success", "success"),
    )
