"""User management service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import hash_password
from app.models.user import Role, User, UserRole
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    """User management service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Get user by ID."""
        stmt = select(User).where(User.id == user_id).options(
            selectinload(User.roles).selectinload(lambda x: x.role),
            selectinload(User.registrar),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_username(self, username: str) -> User | None:
        """Get user by username."""
        stmt = select(User).where(User.username == username)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        """Get user by email."""
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_users(
        self,
        registrar_id: UUID | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[User], int]:
        """List users with filtering and pagination."""
        stmt = select(User).options(
            selectinload(User.roles).selectinload(lambda x: x.role),
            selectinload(User.registrar),
        )

        # Filters
        if registrar_id:
            stmt = stmt.where(User.registrar_id == registrar_id)
        if is_active is not None:
            stmt = stmt.where(User.is_active == is_active)
        if search:
            search_term = f"%{search}%"
            stmt = stmt.where(
                (User.username.ilike(search_term))
                | (User.email.ilike(search_term))
                | (User.first_name.ilike(search_term))
                | (User.last_name.ilike(search_term))
            )

        # Count total
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = await self.db.scalar(count_stmt)

        # Pagination
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        stmt = stmt.order_by(User.created_at.desc())

        result = await self.db.execute(stmt)
        users = result.scalars().all()

        return list(users), total or 0

    async def create(self, user_data: UserCreate, created_by: UUID | None = None) -> User:
        """Create a new user."""
        # Check for existing username/email
        existing = await self.get_by_username(user_data.username)
        if existing:
            raise ValueError("Username already exists")

        existing = await self.get_by_email(user_data.email)
        if existing:
            raise ValueError("Email already exists")

        # Create user
        user = User(
            email=user_data.email,
            username=user_data.username,
            password_hash=hash_password(user_data.password),
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            phone=user_data.phone,
            registrar_id=user_data.registrar_id,
            is_active=user_data.is_active,
        )
        self.db.add(user)
        await self.db.flush()

        # Assign roles
        if user_data.role_ids:
            for role_id in user_data.role_ids:
                user_role = UserRole(
                    user_id=user.id,
                    role_id=role_id,
                    granted_by=created_by,
                )
                self.db.add(user_role)

        await self.db.commit()
        await self.db.refresh(user)
        return await self.get_by_id(user.id)

    async def update(self, user_id: UUID, user_data: UserUpdate) -> User | None:
        """Update a user."""
        user = await self.get_by_id(user_id)
        if not user:
            return None

        # Update fields
        update_data = user_data.model_dump(exclude_unset=True, exclude={"role_ids"})
        for field, value in update_data.items():
            setattr(user, field, value)

        # Update roles if provided
        if user_data.role_ids is not None:
            # Remove existing roles
            for user_role in user.roles:
                await self.db.delete(user_role)

            # Add new roles
            for role_id in user_data.role_ids:
                user_role = UserRole(user_id=user.id, role_id=role_id)
                self.db.add(user_role)

        await self.db.commit()
        return await self.get_by_id(user_id)

    async def delete(self, user_id: UUID) -> bool:
        """Delete a user."""
        user = await self.get_by_id(user_id)
        if not user:
            return False

        await self.db.delete(user)
        await self.db.commit()
        return True

    async def suspend(self, user_id: UUID) -> User | None:
        """Suspend a user."""
        user = await self.get_by_id(user_id)
        if not user:
            return None

        user.is_active = False
        await self.db.commit()
        return user

    async def activate(self, user_id: UUID) -> User | None:
        """Activate a user."""
        user = await self.get_by_id(user_id)
        if not user:
            return None

        user.is_active = True
        await self.db.commit()
        return user

    # Role management
    async def get_all_roles(self) -> list[Role]:
        """Get all available roles."""
        stmt = select(Role).order_by(Role.name)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_role_by_id(self, role_id: UUID) -> Role | None:
        """Get role by ID."""
        stmt = select(Role).where(Role.id == role_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def assign_role(
        self,
        user_id: UUID,
        role_id: UUID,
        granted_by: UUID | None = None,
    ) -> bool:
        """Assign a role to a user."""
        # Check if already assigned
        stmt = select(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id,
        )
        result = await self.db.execute(stmt)
        if result.scalar_one_or_none():
            return False  # Already assigned

        user_role = UserRole(
            user_id=user_id,
            role_id=role_id,
            granted_by=granted_by,
        )
        self.db.add(user_role)
        await self.db.commit()
        return True

    async def revoke_role(self, user_id: UUID, role_id: UUID) -> bool:
        """Revoke a role from a user."""
        stmt = select(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id,
        )
        result = await self.db.execute(stmt)
        user_role = result.scalar_one_or_none()

        if not user_role:
            return False

        await self.db.delete(user_role)
        await self.db.commit()
        return True
