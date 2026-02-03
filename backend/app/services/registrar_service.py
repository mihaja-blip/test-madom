"""Registrar management service."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import generate_api_key, hash_password
from app.models.registrar import Registrar, RegistrarStatus
from app.schemas.registrar import RegistrarCreate, RegistrarUpdate


class RegistrarService:
    """Registrar management service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, registrar_id: UUID) -> Registrar | None:
        """Get registrar by ID."""
        stmt = select(Registrar).where(Registrar.id == registrar_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_code(self, code: str) -> Registrar | None:
        """Get registrar by code."""
        stmt = select(Registrar).where(Registrar.code == code.upper())
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_registrars(
        self,
        status: RegistrarStatus | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Registrar], int]:
        """List registrars with filtering and pagination."""
        stmt = select(Registrar)

        # Filters
        if status:
            stmt = stmt.where(Registrar.status == status)
        if search:
            search_term = f"%{search}%"
            stmt = stmt.where(
                (Registrar.name.ilike(search_term))
                | (Registrar.code.ilike(search_term))
                | (Registrar.organization.ilike(search_term))
            )

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(Registrar.name)

        result = await self.db.execute(stmt)
        registrars = result.scalars().all()

        return list(registrars), total or 0

    async def create(self, registrar_data: RegistrarCreate) -> Registrar:
        """Create a new registrar."""
        # Check for existing code
        existing = await self.get_by_code(registrar_data.code)
        if existing:
            raise ValueError("Registrar code already exists")

        registrar = Registrar(
            **registrar_data.model_dump(),
            status=RegistrarStatus.PENDING,
        )
        self.db.add(registrar)
        await self.db.commit()
        await self.db.refresh(registrar)
        return registrar

    async def update(
        self,
        registrar_id: UUID,
        registrar_data: RegistrarUpdate,
    ) -> Registrar | None:
        """Update a registrar."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return None

        update_data = registrar_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(registrar, field, value)

        await self.db.commit()
        await self.db.refresh(registrar)
        return registrar

    async def activate(self, registrar_id: UUID) -> Registrar | None:
        """Activate a registrar."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return None

        registrar.status = RegistrarStatus.ACTIVE
        registrar.activated_at = datetime.now(timezone.utc)
        registrar.suspended_at = None
        registrar.suspension_reason = None

        await self.db.commit()
        return registrar

    async def suspend(
        self,
        registrar_id: UUID,
        reason: str | None = None,
    ) -> Registrar | None:
        """Suspend a registrar."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return None

        registrar.status = RegistrarStatus.SUSPENDED
        registrar.suspended_at = datetime.now(timezone.utc)
        registrar.suspension_reason = reason

        await self.db.commit()
        return registrar

    async def terminate(
        self,
        registrar_id: UUID,
        reason: str | None = None,
    ) -> Registrar | None:
        """Terminate a registrar."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return None

        registrar.status = RegistrarStatus.TERMINATED
        registrar.terminated_at = datetime.now(timezone.utc)
        registrar.termination_reason = reason

        await self.db.commit()
        return registrar

    async def set_epp_credentials(
        self,
        registrar_id: UUID,
        username: str,
        password: str,
    ) -> bool:
        """Set EPP credentials for a registrar."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return False

        registrar.epp_username = username
        registrar.epp_password_hash = hash_password(password)

        await self.db.commit()
        return True

    async def generate_api_key(self, registrar_id: UUID) -> tuple[str, str] | None:
        """Generate a new API key for a registrar. Returns (full_key, prefix)."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return None

        api_key = generate_api_key()
        prefix = api_key[:8]

        registrar.api_key_hash = hash_password(api_key)
        registrar.api_key_prefix = prefix

        await self.db.commit()
        return api_key, prefix

    async def update_allowed_ips(
        self,
        registrar_id: UUID,
        ips: list[str],
    ) -> bool:
        """Update allowed IPs for a registrar."""
        import json

        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            return False

        registrar.allowed_ips = json.dumps(ips) if ips else None

        await self.db.commit()
        return True

    async def get_balance(self, registrar_id: UUID) -> dict:
        """Get registrar balance information."""
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            raise ValueError("Registrar not found")

        return {
            "registrar_id": registrar.id,
            "registrar_name": registrar.name,
            "balance": registrar.balance,
            "credit_limit": registrar.credit_limit,
            "available_balance": registrar.available_balance,
            "low_balance_threshold": registrar.low_balance_threshold,
            "currency": registrar.currency,
            "is_low_balance": float(registrar.balance) < float(registrar.low_balance_threshold),
        }

    async def update_balance(
        self,
        registrar_id: UUID,
        amount: Decimal,
        is_credit: bool = True,
    ) -> Decimal:
        """
        Update registrar balance.
        Returns new balance.
        """
        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            raise ValueError("Registrar not found")

        if is_credit:
            registrar.balance = Decimal(str(registrar.balance)) + amount
        else:
            new_balance = Decimal(str(registrar.balance)) - amount
            if new_balance + Decimal(str(registrar.credit_limit)) < 0:
                raise ValueError("Insufficient balance")
            registrar.balance = new_balance

        await self.db.commit()
        return registrar.balance

    async def get_statistics(self, registrar_id: UUID) -> dict:
        """Get registrar statistics."""
        from app.models.contact import Contact
        from app.models.domain import Domain
        from app.models.host import Host

        registrar = await self.get_by_id(registrar_id)
        if not registrar:
            raise ValueError("Registrar not found")

        # Count domains
        domain_count = await self.db.scalar(
            select(func.count()).where(Domain.registrar_id == registrar_id)
        )

        # Count contacts
        contact_count = await self.db.scalar(
            select(func.count()).where(Contact.registrar_id == registrar_id)
        )

        # Count hosts
        host_count = await self.db.scalar(
            select(func.count()).where(Host.registrar_id == registrar_id)
        )

        return {
            "registrar_id": registrar_id,
            "domain_count": domain_count or 0,
            "contact_count": contact_count or 0,
            "host_count": host_count or 0,
        }
