#!/usr/bin/env python3
"""Create a superuser account."""

import asyncio
import sys
from pathlib import Path
from getpass import getpass

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from sqlalchemy import select
from app.db.session import async_session_maker
from app.core.security import hash_password, validate_password_strength
from app.models.user import User, Role, UserRole, RoleType


async def create_superuser():
    """Create a superuser interactively."""
    print("Create Superuser")
    print("=" * 40)

    username = input("Username: ").strip()
    email = input("Email: ").strip()
    first_name = input("First name: ").strip()
    last_name = input("Last name: ").strip()

    while True:
        password = getpass("Password: ")
        is_valid, errors = validate_password_strength(password)
        if not is_valid:
            print("Password does not meet requirements:")
            for error in errors:
                print(f"  - {error}")
            continue

        confirm = getpass("Confirm password: ")
        if password != confirm:
            print("Passwords do not match")
            continue
        break

    async with async_session_maker() as session:
        # Check if user exists
        stmt = select(User).where((User.username == username) | (User.email == email))
        result = await session.execute(stmt)
        if result.scalar_one_or_none():
            print("Error: User with this username or email already exists")
            return

        # Get system admin role
        stmt = select(Role).where(Role.role_type == RoleType.SYSTEM_ADMIN)
        result = await session.execute(stmt)
        admin_role = result.scalar_one_or_none()

        if not admin_role:
            print("Error: System admin role not found. Run seed_data.py first.")
            return

        # Create user
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            first_name=first_name,
            last_name=last_name,
            is_active=True,
            is_verified=True,
            is_superuser=True,
        )
        session.add(user)
        await session.flush()

        # Assign role
        user_role = UserRole(user_id=user.id, role_id=admin_role.id)
        session.add(user_role)

        await session.commit()
        print(f"\nSuperuser '{username}' created successfully!")


if __name__ == "__main__":
    asyncio.run(create_superuser())
