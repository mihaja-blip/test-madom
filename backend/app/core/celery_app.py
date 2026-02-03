"""Celery application configuration."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "madom",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.domain_tasks",
        "app.tasks.billing_tasks",
        "app.tasks.dns_tasks",
        "app.tasks.notification_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour
    task_soft_time_limit=3300,  # 55 minutes
    worker_prefetch_multiplier=1,
    worker_concurrency=4,
    result_expires=86400,  # 24 hours
    beat_schedule={
        "check-expiring-domains": {
            "task": "app.tasks.domain_tasks.check_expiring_domains",
            "schedule": 86400.0,  # Daily
        },
        "process-pending-deletes": {
            "task": "app.tasks.domain_tasks.process_pending_deletes",
            "schedule": 3600.0,  # Hourly
        },
        "generate-zone-files": {
            "task": "app.tasks.dns_tasks.generate_zone_files",
            "schedule": 300.0,  # Every 5 minutes
        },
        "check-low-balances": {
            "task": "app.tasks.billing_tasks.check_low_balances",
            "schedule": 3600.0,  # Hourly
        },
        "cleanup-expired-sessions": {
            "task": "app.tasks.domain_tasks.cleanup_expired_sessions",
            "schedule": 3600.0,  # Hourly
        },
    },
)
