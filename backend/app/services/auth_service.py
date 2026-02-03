"""Authentication service."""

import io
import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID

import qrcode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    verify_password,
    verify_totp,
)
from app.models.user import User, UserSession
from app.schemas.auth import LoginRequest, LoginResponse, TOTPSetupResponse, UserBasicInfo


class AuthService:
    """Authentication service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def authenticate(
        self,
        login_data: LoginRequest,
        ip_address: str,
        user_agent: str | None = None,
    ) -> tuple[User | None, str | None]:
        """
        Authenticate user with username/password and optional TOTP.
        Returns (user, error_message) tuple.
        """
        # Find user
        stmt = select(User).where(
            (User.username == login_data.username) | (User.email == login_data.username)
        ).options(selectinload(User.roles).selectinload(lambda x: x.role))
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            return None, "Invalid credentials"

        # Check if account is locked
        if user.is_locked:
            return None, "Account is temporarily locked"

        # Check if account is active
        if not user.is_active:
            return None, "Account is inactive"

        # Verify password
        if not verify_password(login_data.password, user.password_hash):
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
            await self.db.commit()
            return None, "Invalid credentials"

        # Check TOTP if enabled
        if user.totp_enabled:
            if not login_data.totp_code:
                return user, "TOTP code required"
            if not verify_totp(user.totp_secret, login_data.totp_code):
                return None, "Invalid TOTP code"

        # Reset failed attempts on successful login
        user.failed_login_attempts = 0
        user.locked_until = None
        user.last_login_at = datetime.now(timezone.utc)
        user.last_login_ip = ip_address

        await self.db.commit()
        return user, None

    async def create_session(
        self,
        user: User,
        ip_address: str,
        user_agent: str | None = None,
    ) -> LoginResponse:
        """Create a new session and return tokens."""
        # Create tokens
        additional_claims = {
            "roles": [ur.role.role_type.value for ur in user.roles],
            "registrar_id": str(user.registrar_id) if user.registrar_id else None,
        }
        access_token = create_access_token(user.id, additional_claims=additional_claims)
        refresh_token = create_refresh_token(user.id)

        # Store session
        token_hash = sha256(refresh_token.encode()).hexdigest()
        session = UserSession(
            user_id=user.id,
            token_hash=token_hash,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        self.db.add(session)
        await self.db.commit()

        # Build response
        registrar_name = None
        if user.registrar:
            registrar_name = user.registrar.name

        user_info = UserBasicInfo(
            id=user.id,
            username=user.username,
            email=user.email,
            first_name=user.first_name,
            last_name=user.last_name,
            roles=[ur.role.role_type.value for ur in user.roles],
            registrar_id=user.registrar_id,
            registrar_name=registrar_name,
            totp_enabled=user.totp_enabled,
        )

        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=user_info,
        )

    async def refresh_tokens(
        self,
        refresh_token: str,
        ip_address: str,
        user_agent: str | None = None,
    ) -> LoginResponse | None:
        """Refresh access token using refresh token."""
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            return None

        # Verify session exists and is valid
        token_hash = sha256(refresh_token.encode()).hexdigest()
        stmt = select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.is_active == True,
        )
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if not session or session.is_expired:
            return None

        # Get user
        user_id = UUID(payload["sub"])
        stmt = select(User).where(User.id == user_id).options(
            selectinload(User.roles).selectinload(lambda x: x.role),
            selectinload(User.registrar),
        )
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not user.is_active:
            return None

        # Invalidate old session
        session.is_active = False

        # Create new session
        return await self.create_session(user, ip_address, user_agent)

    async def logout(self, refresh_token: str) -> bool:
        """Logout user by invalidating session."""
        token_hash = sha256(refresh_token.encode()).hexdigest()
        stmt = select(UserSession).where(UserSession.token_hash == token_hash)
        result = await self.db.execute(stmt)
        session = result.scalar_one_or_none()

        if session:
            session.is_active = False
            await self.db.commit()
            return True
        return False

    async def setup_totp(self, user_id: UUID) -> TOTPSetupResponse:
        """Setup TOTP for a user."""
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            raise ValueError("User not found")

        # Generate secret
        secret = generate_totp_secret()
        user.totp_secret = secret

        # Generate provisioning URI
        uri = get_totp_uri(secret, user.email)

        # Generate QR code
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(uri)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")

        # Convert to base64
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        qr_base64 = base64.b64encode(buffer.getvalue()).decode()

        await self.db.commit()

        return TOTPSetupResponse(
            secret=secret,
            provisioning_uri=uri,
            qr_code_base64=f"data:image/png;base64,{qr_base64}",
        )

    async def verify_totp_setup(self, user_id: UUID, code: str) -> bool:
        """Verify TOTP setup with initial code."""
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not user.totp_secret:
            return False

        if verify_totp(user.totp_secret, code):
            user.totp_enabled = True
            user.totp_verified_at = datetime.now(timezone.utc)
            await self.db.commit()
            return True

        return False

    async def disable_totp(self, user_id: UUID) -> bool:
        """Disable TOTP for a user."""
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            return False

        user.totp_enabled = False
        user.totp_secret = None
        user.totp_verified_at = None
        await self.db.commit()
        return True

    async def change_password(
        self,
        user_id: UUID,
        current_password: str,
        new_password: str,
    ) -> tuple[bool, str | None]:
        """Change user password."""
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user:
            return False, "User not found"

        if not verify_password(current_password, user.password_hash):
            return False, "Current password is incorrect"

        user.password_hash = hash_password(new_password)
        user.password_changed_at = datetime.now(timezone.utc)
        await self.db.commit()

        return True, None

    async def get_user_by_id(self, user_id: UUID) -> User | None:
        """Get user by ID with roles loaded."""
        stmt = select(User).where(User.id == user_id).options(
            selectinload(User.roles).selectinload(lambda x: x.role),
            selectinload(User.registrar),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
