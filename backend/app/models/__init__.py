"""SQLAlchemy models."""

from app.models.audit import AuditLog, LoginLog
from app.models.contact import Contact, ContactRole
from app.models.dnssec import DnssecRecord
from app.models.document import Document
from app.models.domain import Domain, DomainContact, DomainHost, DomainStatus
from app.models.finance import (
    FinancialTransaction,
    Invoice,
    InvoiceItem,
    PriceGrid,
    TransactionType,
)
from app.models.host import Host
from app.models.registrar import Registrar, RegistrarStatus
from app.models.system import (
    EmailTemplate,
    IPWhitelist,
    ReservedDomain,
    SystemSetting,
    TLD,
)
from app.models.user import Role, User, UserRole, UserSession

__all__ = [
    # User & Auth
    "User",
    "Role",
    "UserRole",
    "UserSession",
    # Registrar
    "Registrar",
    "RegistrarStatus",
    # Domain
    "Domain",
    "DomainStatus",
    "DomainContact",
    "DomainHost",
    # Contact
    "Contact",
    "ContactRole",
    # Host
    "Host",
    # DNSSEC
    "DnssecRecord",
    # Finance
    "FinancialTransaction",
    "TransactionType",
    "Invoice",
    "InvoiceItem",
    "PriceGrid",
    # Audit
    "AuditLog",
    "LoginLog",
    # System
    "SystemSetting",
    "ReservedDomain",
    "IPWhitelist",
    "EmailTemplate",
    "TLD",
    # Document
    "Document",
]
