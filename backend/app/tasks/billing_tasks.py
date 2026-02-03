"""Billing-related Celery tasks."""

from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.billing_tasks.check_low_balances")
def check_low_balances():
    """Check for registrars with low balances and send alerts."""
    import asyncio
    from sqlalchemy import select
    from app.db.session import async_session_maker
    from app.models.registrar import Registrar, RegistrarStatus

    async def _check():
        async with async_session_maker() as session:
            stmt = select(Registrar).where(
                Registrar.status == RegistrarStatus.ACTIVE,
            )
            result = await session.execute(stmt)
            registrars = result.scalars().all()

            low_balance_count = 0
            for registrar in registrars:
                if float(registrar.balance) < float(registrar.low_balance_threshold):
                    # TODO: Send notification email
                    print(f"Low balance alert for {registrar.name}: {registrar.balance} {registrar.currency}")
                    low_balance_count += 1

            return low_balance_count

    return asyncio.run(_check())
