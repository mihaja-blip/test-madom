"""User management endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import ActiveUser, ClientIP, DbSession, SystemAdmin
from app.models.audit import AuditAction
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.schemas.user import (
    RoleResponse,
    UserCreate,
    UserResponse,
    UserRoleAssign,
    UserUpdate,
)
from app.services.audit_service import AuditService
from app.services.user_service import UserService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[UserResponse])
async def list_users(
    db: DbSession,
    current_user: SystemAdmin,
    registrar_id: UUID | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List users (admin only)."""
    user_service = UserService(db)
    users, total = await user_service.list_users(
        registrar_id=registrar_id,
        is_active=is_active,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_user_to_response(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_data: UserCreate,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Create a new user (admin only)."""
    user_service = UserService(db)

    try:
        user = await user_service.create(user_data, created_by=current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.USER_CREATE,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _user_to_response(user)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get user by ID."""
    # Users can view their own profile, admins can view any
    if user_id != current_user.id and not current_user.is_superuser:
        if not any(ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view other users",
            )

    user_service = UserService(db)
    user = await user_service.get_by_id(user_id)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    return _user_to_response(user)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    user_data: UserUpdate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Update a user."""
    # Users can update their own profile (limited), admins can update any
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if user_id != current_user.id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot update other users",
        )

    # Non-admins can only update limited fields
    if not is_admin and user_data.role_ids is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify roles",
        )

    user_service = UserService(db)
    user = await user_service.update(user_id, user_data)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.USER_UPDATE,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _user_to_response(user)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Delete a user (admin only)."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account",
        )

    user_service = UserService(db)
    user = await user_service.get_by_id(user_id)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    username = user.username
    await user_service.delete(user_id)

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.USER_DELETE,
        resource_type="user",
        resource_id=user_id,
        resource_name=username,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )


@router.post("/{user_id}/suspend")
async def suspend_user(
    user_id: UUID,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Suspend a user (admin only)."""
    user_service = UserService(db)
    user = await user_service.suspend(user_id)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.USER_SUSPEND,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _user_to_response(user)


@router.post("/{user_id}/activate")
async def activate_user(
    user_id: UUID,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Activate a user (admin only)."""
    user_service = UserService(db)
    user = await user_service.activate(user_id)

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.USER_ACTIVATE,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
    )

    return _user_to_response(user)


@router.get("/roles/all", response_model=list[RoleResponse])
async def list_roles(
    db: DbSession,
    current_user: SystemAdmin,
):
    """List all roles (admin only)."""
    user_service = UserService(db)
    roles = await user_service.get_all_roles()
    return [
        RoleResponse(
            id=r.id,
            name=r.name,
            role_type=r.role_type.value,
            description=r.description,
            is_system=r.is_system,
        )
        for r in roles
    ]


@router.post("/{user_id}/roles")
async def assign_roles(
    user_id: UUID,
    role_data: UserRoleAssign,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Assign roles to a user (admin only)."""
    user_service = UserService(db)

    user = await user_service.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    for role_id in role_data.role_ids:
        await user_service.assign_role(user_id, role_id, granted_by=current_user.id)

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.ROLE_ASSIGN,
        resource_type="user",
        resource_id=user.id,
        resource_name=user.username,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        new_values={"role_ids": [str(r) for r in role_data.role_ids]},
    )

    # Refresh user
    user = await user_service.get_by_id(user_id)
    return _user_to_response(user)


def _user_to_response(user) -> UserResponse:
    """Convert User model to UserResponse."""
    return UserResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.phone,
        is_active=user.is_active,
        is_verified=user.is_verified,
        is_superuser=user.is_superuser,
        totp_enabled=user.totp_enabled,
        registrar_id=user.registrar_id,
        registrar_name=user.registrar.name if user.registrar else None,
        roles=[
            RoleResponse(
                id=ur.role.id,
                name=ur.role.name,
                role_type=ur.role.role_type.value,
                description=ur.role.description,
                is_system=ur.role.is_system,
            )
            for ur in user.roles
        ],
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )
