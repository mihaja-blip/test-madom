"""Pydantic schemas for API validation."""

from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    RefreshTokenRequest,
    TokenPayload,
    TOTPSetupResponse,
    TOTPVerifyRequest,
)
from app.schemas.base import BaseResponse, PaginatedResponse, StatusResponse
from app.schemas.contact import (
    ContactCreate,
    ContactResponse,
    ContactUpdate,
)
from app.schemas.domain import (
    DomainCreate,
    DomainRenew,
    DomainResponse,
    DomainTransferRequest,
    DomainUpdate,
)
from app.schemas.finance import (
    InvoiceCreate,
    InvoiceResponse,
    PriceGridCreate,
    PriceGridResponse,
    TransactionCreate,
    TransactionResponse,
)
from app.schemas.host import (
    HostCreate,
    HostResponse,
    HostUpdate,
)
from app.schemas.registrar import (
    RegistrarCreate,
    RegistrarResponse,
    RegistrarUpdate,
)
from app.schemas.user import (
    UserCreate,
    UserResponse,
    UserUpdate,
)

__all__ = [
    # Base
    "BaseResponse",
    "PaginatedResponse",
    "StatusResponse",
    # Auth
    "LoginRequest",
    "LoginResponse",
    "RefreshTokenRequest",
    "TokenPayload",
    "TOTPSetupResponse",
    "TOTPVerifyRequest",
    # User
    "UserCreate",
    "UserResponse",
    "UserUpdate",
    # Registrar
    "RegistrarCreate",
    "RegistrarResponse",
    "RegistrarUpdate",
    # Domain
    "DomainCreate",
    "DomainResponse",
    "DomainUpdate",
    "DomainRenew",
    "DomainTransferRequest",
    # Contact
    "ContactCreate",
    "ContactResponse",
    "ContactUpdate",
    # Host
    "HostCreate",
    "HostResponse",
    "HostUpdate",
    # Finance
    "TransactionCreate",
    "TransactionResponse",
    "InvoiceCreate",
    "InvoiceResponse",
    "PriceGridCreate",
    "PriceGridResponse",
]
