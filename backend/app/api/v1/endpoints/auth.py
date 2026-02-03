"""Authentication endpoints."""

from fastapi import APIRouter, HTTPException, Request, status

from app.api.deps import ActiveUser, ClientIP, DbSession
from app.models.audit import AuditAction
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    RefreshTokenRequest,
    TOTPSetupResponse,
    TOTPVerifyRequest,
)
from app.schemas.base import StatusResponse
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/login", response_model=LoginResponse)
async def login(
    login_data: LoginRequest,
    request: Request,
    db: DbSession,
    client_ip: ClientIP,
):
    """Authenticate user and return tokens."""
    auth_service = AuthService(db)
    audit_service = AuditService(db)
    user_agent = request.headers.get("User-Agent")

    user, error = await auth_service.authenticate(login_data, client_ip, user_agent)

    if error:
        # Check if TOTP required
        if user and error == "TOTP code required":
            return LoginResponse(
                access_token="",
                refresh_token="",
                expires_in=0,
                user=None,
                requires_totp=True,
            )

        # Log failed attempt
        await audit_service.log_login(
            username=login_data.username,
            success=False,
            ip_address=client_ip,
            user_id=user.id if user else None,
            failure_reason=error,
            user_agent=user_agent,
        )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error,
        )

    # Create session and tokens
    response = await auth_service.create_session(user, client_ip, user_agent)

    # Log successful login
    await audit_service.log_login(
        username=login_data.username,
        success=True,
        ip_address=client_ip,
        user_id=user.id,
        email=user.email,
        user_agent=user_agent,
        totp_used=user.totp_enabled,
        totp_success=True if login_data.totp_code else None,
    )

    return response


@router.post("/refresh", response_model=LoginResponse)
async def refresh_token(
    refresh_data: RefreshTokenRequest,
    request: Request,
    db: DbSession,
    client_ip: ClientIP,
):
    """Refresh access token."""
    auth_service = AuthService(db)
    user_agent = request.headers.get("User-Agent")

    response = await auth_service.refresh_tokens(
        refresh_data.refresh_token,
        client_ip,
        user_agent,
    )

    if not response:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    return response


@router.post("/logout", response_model=StatusResponse)
async def logout(
    refresh_data: RefreshTokenRequest,
    db: DbSession,
    current_user: ActiveUser,
):
    """Logout user and invalidate session."""
    auth_service = AuthService(db)
    await auth_service.logout(refresh_data.refresh_token)

    return StatusResponse(status="logged_out", message="Successfully logged out")


@router.post("/totp/setup", response_model=TOTPSetupResponse)
async def setup_totp(
    db: DbSession,
    current_user: ActiveUser,
):
    """Setup TOTP 2FA for current user."""
    if current_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TOTP is already enabled",
        )

    auth_service = AuthService(db)
    return await auth_service.setup_totp(current_user.id)


@router.post("/totp/verify", response_model=StatusResponse)
async def verify_totp(
    verify_data: TOTPVerifyRequest,
    db: DbSession,
    current_user: ActiveUser,
):
    """Verify and enable TOTP 2FA."""
    auth_service = AuthService(db)
    success = await auth_service.verify_totp_setup(current_user.id, verify_data.code)

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code",
        )

    return StatusResponse(status="enabled", message="TOTP 2FA has been enabled")


@router.post("/totp/disable", response_model=StatusResponse)
async def disable_totp(
    verify_data: TOTPVerifyRequest,
    db: DbSession,
    current_user: ActiveUser,
):
    """Disable TOTP 2FA."""
    if not current_user.totp_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="TOTP is not enabled",
        )

    # Verify code before disabling
    from app.core.security import verify_totp

    if not verify_totp(current_user.totp_secret, verify_data.code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid TOTP code",
        )

    auth_service = AuthService(db)
    await auth_service.disable_totp(current_user.id)

    return StatusResponse(status="disabled", message="TOTP 2FA has been disabled")


@router.post("/password/change", response_model=StatusResponse)
async def change_password(
    password_data: PasswordChangeRequest,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Change current user's password."""
    if password_data.new_password != password_data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match",
        )

    # Validate password strength
    from app.core.security import validate_password_strength

    is_valid, errors = validate_password_strength(password_data.new_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": "Password does not meet requirements", "errors": errors},
        )

    auth_service = AuthService(db)
    success, error = await auth_service.change_password(
        current_user.id,
        password_data.current_password,
        password_data.new_password,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error,
        )

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.PASSWORD_CHANGE,
        resource_type="user",
        resource_id=current_user.id,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return StatusResponse(status="changed", message="Password has been changed")


@router.get("/me")
async def get_current_user_info(
    current_user: ActiveUser,
):
    """Get current user information."""
    return {
        "id": str(current_user.id),
        "username": current_user.username,
        "email": current_user.email,
        "first_name": current_user.first_name,
        "last_name": current_user.last_name,
        "roles": [ur.role.role_type.value for ur in current_user.roles],
        "registrar_id": str(current_user.registrar_id) if current_user.registrar_id else None,
        "registrar_name": current_user.registrar.name if current_user.registrar else None,
        "totp_enabled": current_user.totp_enabled,
        "is_superuser": current_user.is_superuser,
    }
