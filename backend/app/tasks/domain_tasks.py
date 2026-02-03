"""Domain-related Celery tasks."""

from datetime import datetime, timedelta, timezone

from celery import shared_task

from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.domain_tasks.check_expiring_domains")
def check_expiring_domains():
    """Check for domains expiring soon and send notifications."""
    import asyncio
    from sqlalchemy import select
    from app.db.session import async_session_maker
    from app.models.domain import Domain

    async def _check():
        async with async_session_maker() as session:
            # Find domains expiring in next 30 days
            expiry_date = datetime.now(timezone.utc) + timedelta(days=30)

            stmt = select(Domain).where(
                Domain.expiration_date <= expiry_date,
                Domain.expiration_date > datetime.now(timezone.utc),
                Domain.deleted_at.is_(None),
            )
            result = await session.execute(stmt)
            domains = result.scalars().all()

            for domain in domains:
                days_until_expiry = (domain.expiration_date - datetime.now(timezone.utc)).days
                # TODO: Send notification email
                print(f"Domain {domain.name}.{domain.tld} expires in {days_until_expiry} days")

            return len(domains)

    return asyncio.run(_check())


@celery_app.task(name="app.tasks.domain_tasks.process_pending_deletes")
def process_pending_deletes():
    """Process domains in pending delete state."""
    import asyncio
    from sqlalchemy import select
    from app.db.session import async_session_maker
    from app.models.domain import Domain, DomainStatus

    async def _process():
        async with async_session_maker() as session:
            now = datetime.now(timezone.utc)

            # Find domains past redemption period
            stmt = select(Domain).where(
                Domain.redemption_expires_at.isnot(None),
                Domain.redemption_expires_at <= now,
                Domain.purge_date.is_(None),
            )
            result = await session.execute(stmt)
            domains = result.scalars().all()

            for domain in domains:
                # Move to pending delete (5 day grace before purge)
                domain.pending_delete_at = now
                domain.purge_date = now + timedelta(days=5)
                domain.add_status(DomainStatus.PENDING_DELETE)

            await session.commit()
            return len(domains)

    return asyncio.run(_process())


@celery_app.task(name="app.tasks.domain_tasks.cleanup_expired_sessions")
def cleanup_expired_sessions():
    """Clean up expired user sessions."""
    import asyncio
    from sqlalchemy import delete
    from app.db.session import async_session_maker
    from app.models.user import UserSession

    async def _cleanup():
        async with async_session_maker() as session:
            stmt = delete(UserSession).where(
                UserSession.expires_at < datetime.now(timezone.utc)
            )
            result = await session.execute(stmt)
            await session.commit()
            return result.rowcount

    return asyncio.run(_cleanup())
