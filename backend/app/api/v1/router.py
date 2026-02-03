"""API v1 router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    contacts,
    domains,
    finance,
    hosts,
    registrars,
    reports,
    users,
    dns,
)

api_router = APIRouter()

# Include all endpoint routers
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["Users"])
api_router.include_router(registrars.router, prefix="/registrars", tags=["Registrars"])
api_router.include_router(domains.router, prefix="/domains", tags=["Domains"])
api_router.include_router(contacts.router, prefix="/contacts", tags=["Contacts"])
api_router.include_router(hosts.router, prefix="/hosts", tags=["Hosts"])
api_router.include_router(finance.router, prefix="/finance", tags=["Finance"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports"])
api_router.include_router(dns.router, prefix="/dns", tags=["DNS"])
