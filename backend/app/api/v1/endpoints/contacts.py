"""Contact management endpoints."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import ActiveUser, ClientIP, DbSession
from app.models.audit import AuditAction
from app.models.user import RoleType
from app.schemas.base import PaginatedResponse
from app.schemas.contact import ContactCreate, ContactMerge, ContactResponse, ContactUpdate
from app.services.audit_service import AuditService
from app.services.contact_service import ContactService
from app.services.registrar_service import RegistrarService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[ContactResponse])
async def list_contacts(
    db: DbSession,
    current_user: ActiveUser,
    registrar_id: UUID | None = None,
    search: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """List contacts with filtering."""
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin:
        if registrar_id and registrar_id != current_user.registrar_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot view other registrar's contacts",
            )
        registrar_id = current_user.registrar_id

    contact_service = ContactService(db)
    contacts, total = await contact_service.list_contacts(
        registrar_id=registrar_id,
        search=search,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        items=[_contact_to_response(c) for c in contacts],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size,
    )


@router.post("", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def create_contact(
    contact_data: ContactCreate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Create a new contact."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    # Get registrar code for handle generation
    registrar_service = RegistrarService(db)
    registrar = await registrar_service.get_by_id(current_user.registrar_id)

    if not registrar:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Registrar not found")

    contact_service = ContactService(db)

    try:
        contact = await contact_service.create(
            contact_data, current_user.registrar_id, registrar.code
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.CONTACT_CREATE,
        resource_type="contact",
        resource_id=contact.id,
        resource_name=contact.handle,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _contact_to_response(contact)


@router.get("/{contact_id}", response_model=ContactResponse)
async def get_contact(
    contact_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get contact by ID."""
    contact_service = ContactService(db)
    contact = await contact_service.get_by_id(contact_id)

    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin and contact.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's contact",
        )

    return _contact_to_response(contact)


@router.get("/handle/{handle}", response_model=ContactResponse)
async def get_contact_by_handle(
    handle: str,
    db: DbSession,
    current_user: ActiveUser,
):
    """Get contact by handle."""
    contact_service = ContactService(db)
    contact = await contact_service.get_by_handle(handle)

    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    # Check access
    is_admin = current_user.is_superuser or any(
        ur.role.role_type == RoleType.SYSTEM_ADMIN for ur in current_user.roles
    )

    if not is_admin and contact.registrar_id != current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view other registrar's contact",
        )

    return _contact_to_response(contact)


@router.put("/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: UUID,
    contact_data: ContactUpdate,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Update a contact."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    contact_service = ContactService(db)

    try:
        contact = await contact_service.update(
            contact_id, contact_data, current_user.registrar_id
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.CONTACT_UPDATE,
        resource_type="contact",
        resource_id=contact.id,
        resource_name=contact.handle,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )

    return _contact_to_response(contact)


@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(
    contact_id: UUID,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Delete a contact."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    contact_service = ContactService(db)
    contact = await contact_service.get_by_id(contact_id)

    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact not found")

    handle = contact.handle

    try:
        await contact_service.delete(contact_id, current_user.registrar_id)
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.CONTACT_DELETE,
        resource_type="contact",
        resource_id=contact_id,
        resource_name=handle,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
    )


@router.post("/merge", response_model=ContactResponse)
async def merge_contacts(
    merge_data: ContactMerge,
    db: DbSession,
    current_user: ActiveUser,
    client_ip: ClientIP,
):
    """Merge multiple contacts into one."""
    if not current_user.registrar_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not associated with a registrar",
        )

    contact_service = ContactService(db)

    try:
        contact = await contact_service.merge_contacts(
            merge_data.source_contact_ids,
            merge_data.target_contact_id,
            current_user.registrar_id,
        )
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if not contact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target contact not found")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.CONTACT_UPDATE,
        resource_type="contact",
        resource_id=contact.id,
        resource_name=contact.handle,
        user_id=current_user.id,
        username=current_user.username,
        registrar_id=current_user.registrar_id,
        ip_address=client_ip,
        description=f"Merged {len(merge_data.source_contact_ids)} contacts",
    )

    return _contact_to_response(contact)


def _contact_to_response(contact) -> ContactResponse:
    """Convert Contact model to ContactResponse."""
    return ContactResponse(
        id=contact.id,
        handle=contact.handle,
        registrar_id=contact.registrar_id,
        registrar_name=contact.registrar.name if contact.registrar else None,
        contact_type=contact.contact_type,
        name=contact.name,
        organization=contact.organization,
        street1=contact.street1,
        street2=contact.street2,
        street3=contact.street3,
        city=contact.city,
        state_province=contact.state_province,
        postal_code=contact.postal_code,
        country_code=contact.country_code,
        email=contact.email,
        phone=contact.phone,
        phone_ext=contact.phone_ext,
        fax=contact.fax,
        fax_ext=contact.fax_ext,
        statuses=contact.status_list,
        email_verified=contact.email_verified,
        phone_verified=contact.phone_verified,
        id_verified=contact.id_verified,
        linked_domains_count=len(contact.domain_associations) if contact.domain_associations else 0,
        disclose_name=contact.disclose_name,
        disclose_organization=contact.disclose_organization,
        disclose_address=contact.disclose_address,
        disclose_phone=contact.disclose_phone,
        disclose_fax=contact.disclose_fax,
        disclose_email=contact.disclose_email,
        created_at=contact.created_at,
        updated_at=contact.updated_at,
    )
