"""Domain management service."""

import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import generate_auth_code
from app.models.contact import Contact
from app.models.dnssec import DnssecRecord
from app.models.domain import Domain, DomainContact, DomainContactType, DomainHost, DomainStatus
from app.models.host import Host
from app.models.registrar import Registrar
from app.models.system import ReservedDomain
from app.schemas.domain import (
    DomainAvailability,
    DomainCreate,
    DomainRenew,
    DomainRestore,
    DomainStatusUpdate,
    DomainTransferRequest,
    DomainUpdate,
)


class DomainService:
    """Domain management service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, domain_id: UUID) -> Domain | None:
        """Get domain by ID with all related data."""
        stmt = select(Domain).where(Domain.id == domain_id).options(
            selectinload(Domain.registrar),
            selectinload(Domain.contacts).selectinload(DomainContact.contact),
            selectinload(Domain.hosts).selectinload(DomainHost.host),
            selectinload(Domain.dnssec_records),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str, tld: str) -> Domain | None:
        """Get domain by name and TLD."""
        stmt = select(Domain).where(
            Domain.name == name.lower(),
            Domain.tld == tld.lower(),
        ).options(
            selectinload(Domain.registrar),
            selectinload(Domain.contacts).selectinload(DomainContact.contact),
            selectinload(Domain.hosts).selectinload(DomainHost.host),
            selectinload(Domain.dnssec_records),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_domains(
        self,
        registrar_id: UUID | None = None,
        tld: str | None = None,
        status: str | None = None,
        expiring_within_days: int | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Domain], int]:
        """List domains with filtering and pagination."""
        stmt = select(Domain).options(
            selectinload(Domain.registrar),
        )

        # Filters
        if registrar_id:
            stmt = stmt.where(Domain.registrar_id == registrar_id)
        if tld:
            stmt = stmt.where(Domain.tld == tld.lower())
        if status:
            stmt = stmt.where(Domain.statuses.contains(status))
        if expiring_within_days:
            expiry_date = datetime.now(timezone.utc) + timedelta(days=expiring_within_days)
            stmt = stmt.where(Domain.expiration_date <= expiry_date)
        if search:
            stmt = stmt.where(Domain.name.ilike(f"%{search}%"))

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(Domain.name)

        result = await self.db.execute(stmt)
        domains = result.scalars().all()

        return list(domains), total or 0

    async def check_availability(self, name: str, tld: str) -> DomainAvailability:
        """Check if a domain name is available for registration."""
        name = name.lower()
        tld = tld.lower()

        # Check if already registered
        existing = await self.get_by_name(name, tld)
        if existing:
            return DomainAvailability(
                domain_name=name,
                tld=tld,
                available=False,
                reason="Domain is already registered",
            )

        # Check naming rules
        if not self._validate_domain_name(name):
            return DomainAvailability(
                domain_name=name,
                tld=tld,
                available=False,
                reason="Invalid domain name format",
            )

        # Check reserved domains
        stmt = select(ReservedDomain).where(
            ReservedDomain.name == name,
            ReservedDomain.tld == tld,
            ReservedDomain.is_active == True,
        )
        result = await self.db.execute(stmt)
        reserved = result.scalar_one_or_none()

        if reserved:
            if reserved.reservation_type == "blocked":
                return DomainAvailability(
                    domain_name=name,
                    tld=tld,
                    available=False,
                    reason="Domain is blocked",
                )
            elif reserved.reservation_type == "premium":
                return DomainAvailability(
                    domain_name=name,
                    tld=tld,
                    available=True,
                    premium=True,
                    premium_price=reserved.premium_price,
                )

        return DomainAvailability(
            domain_name=name,
            tld=tld,
            available=True,
        )

    def _validate_domain_name(self, name: str) -> bool:
        """Validate domain name format."""
        if len(name) < settings.DOMAIN_MIN_LENGTH:
            return False
        if len(name) > settings.DOMAIN_MAX_LENGTH:
            return False

        # RFC 1035 compliant: letters, digits, hyphens
        # Must start and end with alphanumeric
        pattern = r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$"
        return bool(re.match(pattern, name))

    async def create(
        self,
        domain_data: DomainCreate,
        registrar_id: UUID,
    ) -> Domain:
        """Create a new domain registration."""
        name = domain_data.name.lower()
        tld = domain_data.tld.lower()

        # Check availability
        availability = await self.check_availability(name, tld)
        if not availability.available:
            raise ValueError(f"Domain not available: {availability.reason}")

        # Verify registrar exists and can operate
        stmt = select(Registrar).where(Registrar.id == registrar_id)
        result = await self.db.execute(stmt)
        registrar = result.scalar_one_or_none()
        if not registrar or not registrar.can_operate:
            raise ValueError("Registrar cannot perform operations")

        # Verify contacts exist and belong to registrar
        for contact_input in domain_data.contacts:
            stmt = select(Contact).where(
                Contact.id == contact_input.contact_id,
                Contact.registrar_id == registrar_id,
            )
            result = await self.db.execute(stmt)
            if not result.scalar_one_or_none():
                raise ValueError(f"Contact {contact_input.contact_id} not found")

        # Calculate expiration date
        expiration_date = datetime.now(timezone.utc) + timedelta(
            days=365 * domain_data.period
        )

        # Create domain
        domain = Domain(
            name=name,
            tld=tld,
            registrar_id=registrar_id,
            expiration_date=expiration_date,
            auth_code=generate_auth_code(),
            auto_renew=domain_data.auto_renew,
            whois_privacy=domain_data.whois_privacy,
            statuses=DomainStatus.OK.value,
        )
        self.db.add(domain)
        await self.db.flush()

        # Add contacts
        for contact_input in domain_data.contacts:
            domain_contact = DomainContact(
                domain_id=domain.id,
                contact_id=contact_input.contact_id,
                contact_type=DomainContactType(contact_input.contact_type),
            )
            self.db.add(domain_contact)

        # Add hosts (nameservers)
        if domain_data.hosts:
            for i, host_input in enumerate(domain_data.hosts):
                if host_input.host_id:
                    domain_host = DomainHost(
                        domain_id=domain.id,
                        host_id=host_input.host_id,
                        sort_order=i,
                    )
                    self.db.add(domain_host)

        # Add DNSSEC records
        if domain_data.dnssec:
            for ds in domain_data.dnssec:
                dnssec = DnssecRecord(
                    domain_id=domain.id,
                    key_tag=ds.key_tag,
                    algorithm=ds.algorithm,
                    digest_type=ds.digest_type,
                    digest=ds.digest,
                )
                self.db.add(dnssec)

        await self.db.commit()
        return await self.get_by_id(domain.id)

    async def update(
        self,
        domain_id: UUID,
        domain_data: DomainUpdate,
        registrar_id: UUID,
    ) -> Domain | None:
        """Update a domain."""
        domain = await self.get_by_id(domain_id)
        if not domain:
            return None

        # Verify ownership
        if domain.registrar_id != registrar_id:
            raise PermissionError("Domain belongs to another registrar")

        # Check update prohibited status
        if domain.has_status(DomainStatus.CLIENT_UPDATE_PROHIBITED) or \
           domain.has_status(DomainStatus.SERVER_UPDATE_PROHIBITED):
            raise ValueError("Domain update is prohibited")

        # Update basic fields
        if domain_data.auto_renew is not None:
            domain.auto_renew = domain_data.auto_renew
        if domain_data.whois_privacy is not None:
            domain.whois_privacy = domain_data.whois_privacy

        # Update contacts
        if domain_data.contacts is not None:
            # Remove existing contacts
            for dc in domain.contacts:
                await self.db.delete(dc)

            # Add new contacts
            for contact_input in domain_data.contacts:
                domain_contact = DomainContact(
                    domain_id=domain.id,
                    contact_id=contact_input.contact_id,
                    contact_type=DomainContactType(contact_input.contact_type),
                )
                self.db.add(domain_contact)

        # Update hosts
        if domain_data.hosts is not None:
            # Remove existing hosts
            for dh in domain.hosts:
                await self.db.delete(dh)

            # Add new hosts
            for i, host_input in enumerate(domain_data.hosts):
                if host_input.host_id:
                    domain_host = DomainHost(
                        domain_id=domain.id,
                        host_id=host_input.host_id,
                        sort_order=i,
                    )
                    self.db.add(domain_host)

        # Update DNSSEC
        if domain_data.dnssec is not None:
            # Remove existing records
            for ds in domain.dnssec_records:
                await self.db.delete(ds)

            # Add new records
            for ds in domain_data.dnssec:
                dnssec = DnssecRecord(
                    domain_id=domain.id,
                    key_tag=ds.key_tag,
                    algorithm=ds.algorithm,
                    digest_type=ds.digest_type,
                    digest=ds.digest,
                )
                self.db.add(dnssec)

        await self.db.commit()
        return await self.get_by_id(domain_id)

    async def renew(
        self,
        domain_id: UUID,
        renew_data: DomainRenew,
        registrar_id: UUID,
    ) -> Domain | None:
        """Renew a domain."""
        domain = await self.get_by_id(domain_id)
        if not domain:
            return None

        # Verify ownership
        if domain.registrar_id != registrar_id:
            raise PermissionError("Domain belongs to another registrar")

        # Check renew prohibited status
        if domain.has_status(DomainStatus.CLIENT_RENEW_PROHIBITED) or \
           domain.has_status(DomainStatus.SERVER_RENEW_PROHIBITED):
            raise ValueError("Domain renewal is prohibited")

        # Verify current expiration matches
        if domain.expiration_date.date() != renew_data.current_expiration.date():
            raise ValueError("Current expiration date mismatch")

        # Check max registration years
        new_expiry = domain.expiration_date + timedelta(days=365 * renew_data.period)
        max_expiry = datetime.now(timezone.utc) + timedelta(days=365 * settings.MAX_REGISTRATION_YEARS)
        if new_expiry > max_expiry:
            raise ValueError(f"Cannot extend beyond {settings.MAX_REGISTRATION_YEARS} years from today")

        # Update expiration
        domain.expiration_date = new_expiry
        domain.last_renewed_at = datetime.now(timezone.utc)

        await self.db.commit()
        return await self.get_by_id(domain_id)

    async def delete(
        self,
        domain_id: UUID,
        registrar_id: UUID,
    ) -> bool:
        """Delete (start deletion process for) a domain."""
        domain = await self.get_by_id(domain_id)
        if not domain:
            return False

        # Verify ownership
        if domain.registrar_id != registrar_id:
            raise PermissionError("Domain belongs to another registrar")

        # Check delete prohibited status
        if domain.has_status(DomainStatus.CLIENT_DELETE_PROHIBITED) or \
           domain.has_status(DomainStatus.SERVER_DELETE_PROHIBITED):
            raise ValueError("Domain deletion is prohibited")

        # Start redemption grace period
        domain.deleted_at = datetime.now(timezone.utc)
        domain.redemption_expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.REDEMPTION_PERIOD_DAYS
        )
        domain.add_status(DomainStatus.REDEMPTION_PERIOD)
        domain.add_status(DomainStatus.PENDING_DELETE)

        await self.db.commit()
        return True

    async def restore(
        self,
        domain_id: UUID,
        restore_data: DomainRestore,
        registrar_id: UUID,
    ) -> Domain | None:
        """Restore a domain from redemption grace period."""
        domain = await self.get_by_id(domain_id)
        if not domain:
            return None

        # Verify ownership
        if domain.registrar_id != registrar_id:
            raise PermissionError("Domain belongs to another registrar")

        # Check if in redemption period
        if not domain.is_in_redemption:
            raise ValueError("Domain is not in redemption period")

        # Restore domain
        domain.deleted_at = None
        domain.redemption_expires_at = None
        domain.pending_delete_at = None
        domain.remove_status(DomainStatus.REDEMPTION_PERIOD)
        domain.remove_status(DomainStatus.PENDING_DELETE)

        # Extend registration by 1 year
        domain.expiration_date = datetime.now(timezone.utc) + timedelta(days=365)

        await self.db.commit()
        return await self.get_by_id(domain_id)

    async def update_status(
        self,
        domain_id: UUID,
        status_data: DomainStatusUpdate,
        registrar_id: UUID,
        is_admin: bool = False,
    ) -> Domain | None:
        """Update domain statuses."""
        domain = await self.get_by_id(domain_id)
        if not domain:
            return None

        # Non-admin can only update their own domains
        if not is_admin and domain.registrar_id != registrar_id:
            raise PermissionError("Domain belongs to another registrar")

        # Non-admin can only set client statuses
        client_statuses = [
            DomainStatus.CLIENT_DELETE_PROHIBITED,
            DomainStatus.CLIENT_HOLD,
            DomainStatus.CLIENT_RENEW_PROHIBITED,
            DomainStatus.CLIENT_TRANSFER_PROHIBITED,
            DomainStatus.CLIENT_UPDATE_PROHIBITED,
        ]

        if status_data.add_statuses:
            for status_str in status_data.add_statuses:
                try:
                    status = DomainStatus(status_str)
                    if not is_admin and status not in client_statuses:
                        raise ValueError(f"Cannot set server status: {status_str}")
                    domain.add_status(status)
                except ValueError:
                    raise ValueError(f"Invalid status: {status_str}")

        if status_data.remove_statuses:
            for status_str in status_data.remove_statuses:
                try:
                    status = DomainStatus(status_str)
                    if not is_admin and status not in client_statuses:
                        raise ValueError(f"Cannot remove server status: {status_str}")
                    domain.remove_status(status)
                except ValueError:
                    raise ValueError(f"Invalid status: {status_str}")

        await self.db.commit()
        return await self.get_by_id(domain_id)

    async def regenerate_auth_code(
        self,
        domain_id: UUID,
        registrar_id: UUID,
    ) -> str:
        """Regenerate domain authorization code."""
        domain = await self.get_by_id(domain_id)
        if not domain:
            raise ValueError("Domain not found")

        if domain.registrar_id != registrar_id:
            raise PermissionError("Domain belongs to another registrar")

        domain.auth_code = generate_auth_code()
        domain.auth_code_expires_at = datetime.now(timezone.utc) + timedelta(days=30)

        await self.db.commit()
        return domain.auth_code
