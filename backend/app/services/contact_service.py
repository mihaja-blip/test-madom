"""Contact management service."""

import secrets
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.contact import Contact
from app.schemas.contact import ContactCreate, ContactUpdate


class ContactService:
    """Contact management service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, contact_id: UUID) -> Contact | None:
        """Get contact by ID."""
        stmt = select(Contact).where(Contact.id == contact_id).options(
            selectinload(Contact.registrar),
            selectinload(Contact.domain_associations),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_handle(self, handle: str) -> Contact | None:
        """Get contact by handle."""
        stmt = select(Contact).where(Contact.handle == handle.upper()).options(
            selectinload(Contact.registrar),
            selectinload(Contact.domain_associations),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_contacts(
        self,
        registrar_id: UUID | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Contact], int]:
        """List contacts with filtering and pagination."""
        stmt = select(Contact).options(
            selectinload(Contact.registrar),
        )

        # Filters
        if registrar_id:
            stmt = stmt.where(Contact.registrar_id == registrar_id)
        if search:
            search_term = f"%{search}%"
            stmt = stmt.where(
                (Contact.handle.ilike(search_term))
                | (Contact.name.ilike(search_term))
                | (Contact.email.ilike(search_term))
                | (Contact.organization.ilike(search_term))
            )

        # Count
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(Contact.handle)

        result = await self.db.execute(stmt)
        contacts = result.scalars().all()

        return list(contacts), total or 0

    def _generate_handle(self, registrar_code: str) -> str:
        """Generate a unique contact handle."""
        random_part = secrets.token_hex(4).upper()
        return f"{registrar_code}-{random_part}"

    async def create(
        self,
        contact_data: ContactCreate,
        registrar_id: UUID,
        registrar_code: str,
    ) -> Contact:
        """Create a new contact."""
        # Generate handle if not provided
        handle = contact_data.handle
        if not handle:
            handle = self._generate_handle(registrar_code)

            # Ensure uniqueness
            while await self.get_by_handle(handle):
                handle = self._generate_handle(registrar_code)
        else:
            # Check if handle exists
            existing = await self.get_by_handle(handle)
            if existing:
                raise ValueError("Contact handle already exists")

        contact = Contact(
            handle=handle.upper(),
            registrar_id=registrar_id,
            contact_type=contact_data.contact_type,
            name=contact_data.name,
            organization=contact_data.organization,
            street1=contact_data.street1,
            street2=contact_data.street2,
            street3=contact_data.street3,
            city=contact_data.city,
            state_province=contact_data.state_province,
            postal_code=contact_data.postal_code,
            country_code=contact_data.country_code,
            email=contact_data.email,
            phone=contact_data.phone,
            phone_ext=contact_data.phone_ext,
            fax=contact_data.fax,
            fax_ext=contact_data.fax_ext,
            name_loc=contact_data.name_loc,
            organization_loc=contact_data.organization_loc,
            street1_loc=contact_data.street1_loc,
            street2_loc=contact_data.street2_loc,
            street3_loc=contact_data.street3_loc,
            city_loc=contact_data.city_loc,
            state_province_loc=contact_data.state_province_loc,
            disclose_name=contact_data.disclose_name,
            disclose_organization=contact_data.disclose_organization,
            disclose_address=contact_data.disclose_address,
            disclose_phone=contact_data.disclose_phone,
            disclose_fax=contact_data.disclose_fax,
            disclose_email=contact_data.disclose_email,
        )
        self.db.add(contact)
        await self.db.commit()
        return await self.get_by_id(contact.id)

    async def update(
        self,
        contact_id: UUID,
        contact_data: ContactUpdate,
        registrar_id: UUID,
    ) -> Contact | None:
        """Update a contact."""
        contact = await self.get_by_id(contact_id)
        if not contact:
            return None

        # Verify ownership
        if contact.registrar_id != registrar_id:
            raise PermissionError("Contact belongs to another registrar")

        # Check update prohibited status
        if "clientUpdateProhibited" in contact.status_list or \
           "serverUpdateProhibited" in contact.status_list:
            raise ValueError("Contact update is prohibited")

        update_data = contact_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(contact, field, value)

        await self.db.commit()
        return await self.get_by_id(contact_id)

    async def delete(
        self,
        contact_id: UUID,
        registrar_id: UUID,
    ) -> bool:
        """Delete a contact."""
        contact = await self.get_by_id(contact_id)
        if not contact:
            return False

        # Verify ownership
        if contact.registrar_id != registrar_id:
            raise PermissionError("Contact belongs to another registrar")

        # Check if linked to domains
        if contact.is_linked:
            raise ValueError("Contact is linked to domains and cannot be deleted")

        # Check delete prohibited status
        if "clientDeleteProhibited" in contact.status_list or \
           "serverDeleteProhibited" in contact.status_list:
            raise ValueError("Contact deletion is prohibited")

        await self.db.delete(contact)
        await self.db.commit()
        return True

    async def merge_contacts(
        self,
        source_ids: list[UUID],
        target_id: UUID,
        registrar_id: UUID,
    ) -> Contact | None:
        """Merge multiple contacts into one."""
        from app.models.domain import DomainContact

        target = await self.get_by_id(target_id)
        if not target:
            raise ValueError("Target contact not found")

        if target.registrar_id != registrar_id:
            raise PermissionError("Target contact belongs to another registrar")

        for source_id in source_ids:
            if source_id == target_id:
                continue

            source = await self.get_by_id(source_id)
            if not source:
                continue

            if source.registrar_id != registrar_id:
                continue

            # Update all domain associations to point to target
            stmt = select(DomainContact).where(DomainContact.contact_id == source_id)
            result = await self.db.execute(stmt)
            associations = result.scalars().all()

            for assoc in associations:
                # Check if target already has this role for this domain
                existing = await self.db.execute(
                    select(DomainContact).where(
                        DomainContact.domain_id == assoc.domain_id,
                        DomainContact.contact_type == assoc.contact_type,
                    )
                )
                if existing.scalar_one_or_none():
                    await self.db.delete(assoc)
                else:
                    assoc.contact_id = target_id

            # Delete source contact
            await self.db.delete(source)

        await self.db.commit()
        return await self.get_by_id(target_id)
