"""DNS management endpoints."""

from fastapi import APIRouter, HTTPException

from app.api.deps import ClientIP, DbSession, SystemAdmin
from app.models.audit import AuditAction
from app.services.audit_service import AuditService
from app.services.dns_service import DNSService

router = APIRouter()


@router.get("/zones/{tld}/preview")
async def preview_zone_file(
    tld: str,
    db: DbSession,
    current_user: SystemAdmin,
):
    """Preview zone file content for a TLD (admin only)."""
    dns_service = DNSService(db)

    try:
        zone_content = await dns_service.generate_zone_file(tld)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return {
        "tld": tld,
        "content": zone_content,
    }


@router.post("/zones/{tld}/generate")
async def generate_zone_file(
    tld: str,
    db: DbSession,
    current_user: SystemAdmin,
    client_ip: ClientIP,
):
    """Generate and write zone file for a TLD (admin only)."""
    dns_service = DNSService(db)

    try:
        zone_path = await dns_service.write_zone_file(tld)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write zone file: {str(e)}")

    # Log the action
    audit_service = AuditService(db)
    await audit_service.log(
        action=AuditAction.ZONE_GENERATE,
        resource_type="zone",
        resource_name=tld,
        user_id=current_user.id,
        username=current_user.username,
        ip_address=client_ip,
        description=f"Zone file generated: {zone_path}",
    )

    return {
        "tld": tld,
        "path": zone_path,
        "message": "Zone file generated successfully",
    }


@router.get("/zones/{tld}/stats")
async def get_zone_statistics(
    tld: str,
    db: DbSession,
    current_user: SystemAdmin,
):
    """Get zone statistics for a TLD (admin only)."""
    dns_service = DNSService(db)

    try:
        stats = await dns_service.get_zone_statistics(tld)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    return stats


@router.get("/droplist")
async def get_droplist(
    db: DbSession,
    current_user: SystemAdmin,
    tld: str | None = None,
    days_ahead: int = 30,
):
    """Get list of domains pending deletion (admin only)."""
    dns_service = DNSService(db)
    droplist = await dns_service.get_droplist(tld_name=tld, days_ahead=days_ahead)

    return {
        "count": len(droplist),
        "domains": droplist,
    }


@router.post("/nameservers/validate")
async def validate_nameservers(
    hostnames: list[str],
    db: DbSession,
    current_user: SystemAdmin,
):
    """Validate nameservers by checking DNS resolution (admin only)."""
    dns_service = DNSService(db)

    try:
        results = await dns_service.validate_nameservers(hostnames)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation failed: {str(e)}")

    return {
        "results": results,
    }
