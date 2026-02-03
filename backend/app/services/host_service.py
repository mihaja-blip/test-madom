"""Host (nameserver) management service."""

import json
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.host import Host
from app.schemas.host import HostCreate, HostUpdate


class HostService:
    """Host management service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, host_id: UUID) -> Host | None:
        """Get host by ID."""
        stmt = select(Host).where(Host.id == host_id).options(
            selectinload(Host.registrar),
            selectinload(Host.domain_associations),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Host | None:
        """Get host by name."""
        stmt = select(Host).where(Host.name == name.lower()).options(
            selectinload(Host.registrar),
            selectinload(Host.domain_associations),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_hosts(
        self,
        registrar_id: UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Host], int]:
        """List hosts with filtering and pagination."""
        stmt = select(Host).options(
            selectinload(Host.registrar),
        )

        # Filters
        if registrar_id:
            stmt = stmt.where(Host.registrar_id == registrar_id)
        if search:
            stmt = stmt.where(Host.name.ilike(f"%{search}%"))

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(Host.name)

        result = await self.db.execute(stmt)
        hosts = result.scalars().all()

        return list(hosts), total or 0

    def _is_subordinate(self, hostname: str, tld: str) -> bool:
        """Check if hostname is subordinate to a TLD (requires glue)."""
        return hostname.endswith(f".{tld}")

    async def create(
        self,
        host_data: HostCreate,
        registrar_id: UUID,
        managed_tlds: list[str] | None = None,
    ) -> Host:
        """Create a new host."""
        name = host_data.name.lower()

        # Check if host exists
        existing = await self.get_by_name(name)
        if existing:
            raise ValueError("Host already exists")

        # Determine if glue records are required
        is_glue = False
        parent_domain = None
        if managed_tlds:
            for tld in managed_tlds:
                if self._is_subordinate(name, tld):
                    is_glue = True
                    # Extract parent domain
                    parts = name.rsplit(".", 2)
                    if len(parts) >= 2:
                        parent_domain = f"{parts[-2]}.{parts[-1]}"
                    break

        # Glue hosts require IP addresses
        if is_glue and not host_data.ipv4_addresses and not host_data.ipv6_addresses:
            raise ValueError("Subordinate hosts require at least one IP address")

        host = Host(
            name=name,
            registrar_id=registrar_id,
            is_glue=is_glue,
            parent_domain=parent_domain,
        )

        if host_data.ipv4_addresses:
            host.set_ipv4_addresses(host_data.ipv4_addresses)
        if host_data.ipv6_addresses:
            host.set_ipv6_addresses(host_data.ipv6_addresses)

        self.db.add(host)
        await self.db.commit()
        return await self.get_by_id(host.id)

    async def update(
        self,
        host_id: UUID,
        host_data: HostUpdate,
        registrar_id: UUID,
    ) -> Host | None:
        """Update a host."""
        host = await self.get_by_id(host_id)
        if not host:
            return None

        # Verify ownership
        if host.registrar_id != registrar_id:
            raise PermissionError("Host belongs to another registrar")

        # Check update prohibited status
        if "clientUpdateProhibited" in host.status_list or \
           "serverUpdateProhibited" in host.status_list:
            raise ValueError("Host update is prohibited")

        # Update IP addresses
        if host_data.ipv4_addresses is not None:
            host.set_ipv4_addresses(host_data.ipv4_addresses)
        if host_data.ipv6_addresses is not None:
            host.set_ipv6_addresses(host_data.ipv6_addresses)

        # Glue hosts must have at least one IP
        if host.is_glue and not host.ipv4_list and not host.ipv6_list:
            raise ValueError("Subordinate hosts require at least one IP address")

        await self.db.commit()
        return await self.get_by_id(host_id)

    async def delete(
        self,
        host_id: UUID,
        registrar_id: UUID,
    ) -> bool:
        """Delete a host."""
        host = await self.get_by_id(host_id)
        if not host:
            return False

        # Verify ownership
        if host.registrar_id != registrar_id:
            raise PermissionError("Host belongs to another registrar")

        # Check if linked to domains
        if host.is_linked:
            raise ValueError("Host is linked to domains and cannot be deleted")

        # Check delete prohibited status
        if "clientDeleteProhibited" in host.status_list or \
           "serverDeleteProhibited" in host.status_list:
            raise ValueError("Host deletion is prohibited")

        await self.db.delete(host)
        await self.db.commit()
        return True

    async def get_hosts_for_domain(self, domain_id: UUID) -> list[Host]:
        """Get all hosts associated with a domain."""
        from app.models.domain import DomainHost

        stmt = (
            select(Host)
            .join(DomainHost)
            .where(DomainHost.domain_id == domain_id)
            .order_by(DomainHost.sort_order)
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
