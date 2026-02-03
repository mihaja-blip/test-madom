#!/usr/bin/env python3
"""Seed database with sample data."""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from uuid import uuid4
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_maker
from app.core.security import hash_password, generate_auth_code
from app.models.user import User, Role, UserRole, RoleType
from app.models.registrar import Registrar, RegistrarStatus
from app.models.contact import Contact
from app.models.host import Host
from app.models.domain import Domain, DomainContact, DomainHost, DomainContactType
from app.models.finance import PriceGrid
from app.models.system import TLD


async def seed_roles(session: AsyncSession) -> dict[str, Role]:
    """Create default roles."""
    roles = {}
    role_data = [
        ("System Administrator", RoleType.SYSTEM_ADMIN, "Full system access", True),
        ("Finance Administrator", RoleType.FINANCE_ADMIN, "Financial operations access", True),
        ("Registrar Administrator", RoleType.REGISTRAR_ADMIN, "Registrar management access", True),
        ("Technical Staff", RoleType.TECH, "Technical operations access", True),
        ("Billing Staff", RoleType.BILLING, "Billing operations access", True),
        ("Read Only", RoleType.READONLY, "View-only access", True),
    ]

    for name, role_type, description, is_system in role_data:
        # Check if exists
        stmt = select(Role).where(Role.role_type == role_type)
        result = await session.execute(stmt)
        role = result.scalar_one_or_none()

        if not role:
            role = Role(
                name=name,
                role_type=role_type,
                description=description,
                is_system=is_system,
            )
            session.add(role)

        roles[role_type.value] = role

    await session.flush()
    return roles


async def seed_admin_user(session: AsyncSession, roles: dict) -> User:
    """Create default admin user."""
    stmt = select(User).where(User.username == "admin")
    result = await session.execute(stmt)
    admin = result.scalar_one_or_none()

    if not admin:
        admin = User(
            username="admin",
            email="admin@madom.mg",
            password_hash=hash_password("Admin@123456"),
            first_name="System",
            last_name="Administrator",
            is_active=True,
            is_verified=True,
            is_superuser=True,
        )
        session.add(admin)
        await session.flush()

        # Assign system admin role
        user_role = UserRole(
            user_id=admin.id,
            role_id=roles["system_admin"].id,
        )
        session.add(user_role)

    return admin


async def seed_tlds(session: AsyncSession) -> list[TLD]:
    """Create default TLDs."""
    tlds = []
    tld_data = [
        ("mg", "Madagascar country code TLD", True, 50000, 50000, 50000, 100000),
        ("gov.mg", "Madagascar Government domains", False, 0, 0, 0, 0),
        ("com.mg", "Madagascar Commercial domains", True, 40000, 40000, 40000, 80000),
        ("org.mg", "Madagascar Organization domains", True, 40000, 40000, 40000, 80000),
        ("net.mg", "Madagascar Network domains", True, 40000, 40000, 40000, 80000),
    ]

    for name, desc, is_open, create, renew, transfer, restore in tld_data:
        stmt = select(TLD).where(TLD.name == name)
        result = await session.execute(stmt)
        tld = result.scalar_one_or_none()

        if not tld:
            tld = TLD(
                name=name,
                description=desc,
                is_active=True,
                is_open=is_open,
                min_length=2,
                max_length=63,
                default_create_price=create,
                default_renew_price=renew,
                default_transfer_price=transfer,
                default_restore_price=restore,
                primary_ns="ns1.nic.mg",
            )
            session.add(tld)
        tlds.append(tld)

    await session.flush()
    return tlds


async def seed_sample_registrar(session: AsyncSession, roles: dict) -> Registrar:
    """Create a sample registrar with user."""
    stmt = select(Registrar).where(Registrar.code == "SAMPLE-REG")
    result = await session.execute(stmt)
    registrar = result.scalar_one_or_none()

    if not registrar:
        registrar = Registrar(
            name="Sample Registrar Ltd",
            code="SAMPLE-REG",
            status=RegistrarStatus.ACTIVE,
            organization="Sample Registrar Ltd",
            address="123 Main Street",
            city="Antananarivo",
            country_code="MG",
            postal_code="101",
            email="info@sampleregistrar.mg",
            phone="+261 20 22 123 45",
            tech_email="tech@sampleregistrar.mg",
            abuse_email="abuse@sampleregistrar.mg",
            billing_email="billing@sampleregistrar.mg",
            balance=Decimal("1000000.00"),
            credit_limit=Decimal("500000.00"),
            low_balance_threshold=Decimal("100000.00"),
            currency="MGA",
        )
        session.add(registrar)
        await session.flush()

        # Create registrar user
        reg_user = User(
            username="registrar1",
            email="user@sampleregistrar.mg",
            password_hash=hash_password("Registrar@123"),
            first_name="John",
            last_name="Doe",
            is_active=True,
            is_verified=True,
            registrar_id=registrar.id,
        )
        session.add(reg_user)
        await session.flush()

        # Assign registrar admin role
        user_role = UserRole(
            user_id=reg_user.id,
            role_id=roles["registrar_admin"].id,
        )
        session.add(user_role)

    return registrar


async def seed_sample_data(session: AsyncSession, registrar: Registrar):
    """Create sample contacts, hosts, and domains."""
    # Check if already seeded
    stmt = select(Contact).where(Contact.registrar_id == registrar.id)
    result = await session.execute(stmt)
    if result.first():
        return

    # Create sample contacts
    contacts = []
    contact_data = [
        ("registrant", "John", "Doe", "john@example.mg"),
        ("admin", "Jane", "Smith", "jane@example.mg"),
        ("tech", "Bob", "Tech", "bob@example.mg"),
    ]

    for contact_type, first, last, email in contact_data:
        contact = Contact(
            handle=f"SAMPLE-{contact_type.upper()[:3]}",
            registrar_id=registrar.id,
            contact_type="individual",
            name=f"{first} {last}",
            street1="123 Sample Street",
            city="Antananarivo",
            country_code="MG",
            email=email,
            phone="+261 20 22 000 00",
        )
        session.add(contact)
        contacts.append((contact_type, contact))

    await session.flush()

    # Create sample hosts
    hosts = []
    for i in range(1, 3):
        host = Host(
            name=f"ns{i}.example.mg",
            registrar_id=registrar.id,
            ipv4_addresses=f'["192.0.2.{i}"]',
            is_glue=True,
            parent_domain="example.mg",
        )
        session.add(host)
        hosts.append(host)

    await session.flush()

    # Create sample domain
    from datetime import datetime, timedelta, timezone

    domain = Domain(
        name="example",
        tld="mg",
        registrar_id=registrar.id,
        expiration_date=datetime.now(timezone.utc) + timedelta(days=365),
        auth_code=generate_auth_code(),
        auto_renew=True,
        statuses="ok",
    )
    session.add(domain)
    await session.flush()

    # Link contacts
    for contact_type, contact in contacts:
        dc = DomainContact(
            domain_id=domain.id,
            contact_id=contact.id,
            contact_type=DomainContactType(contact_type if contact_type != "registrant" else "registrant"),
        )
        session.add(dc)

    # Link hosts
    for i, host in enumerate(hosts):
        dh = DomainHost(
            domain_id=domain.id,
            host_id=host.id,
            sort_order=i,
        )
        session.add(dh)


async def seed_price_grids(session: AsyncSession):
    """Create default price grids."""
    stmt = select(PriceGrid).where(PriceGrid.registrar_id.is_(None))
    result = await session.execute(stmt)
    if result.first():
        return

    tld_prices = [
        ("mg", 50000, 50000, 50000, 100000),
        ("com.mg", 40000, 40000, 40000, 80000),
        ("org.mg", 40000, 40000, 40000, 80000),
        ("net.mg", 40000, 40000, 40000, 80000),
    ]

    for tld, create, renew, transfer, restore in tld_prices:
        price_grid = PriceGrid(
            registrar_id=None,  # Default pricing
            tld=tld,
            create_price=Decimal(str(create)),
            renew_price=Decimal(str(renew)),
            transfer_price=Decimal(str(transfer)),
            restore_price=Decimal(str(restore)),
            currency="MGA",
            is_active=True,
        )
        session.add(price_grid)


async def main():
    """Main seed function."""
    print("Starting database seeding...")

    async with async_session_maker() as session:
        try:
            print("Creating roles...")
            roles = await seed_roles(session)

            print("Creating admin user...")
            await seed_admin_user(session, roles)

            print("Creating TLDs...")
            await seed_tlds(session)

            print("Creating sample registrar...")
            registrar = await seed_sample_registrar(session, roles)

            print("Creating sample data...")
            await seed_sample_data(session, registrar)

            print("Creating price grids...")
            await seed_price_grids(session)

            await session.commit()
            print("Database seeding completed successfully!")

        except Exception as e:
            await session.rollback()
            print(f"Error seeding database: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(main())
