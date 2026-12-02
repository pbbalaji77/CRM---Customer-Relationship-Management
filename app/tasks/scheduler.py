"""APScheduler background jobs for Min-Heap task reminder dispatching."""

import os
from datetime import datetime, timezone

from flask import Flask

from app.extensions import db, scheduler
from app.services.notification_service import notify_user
from app.services.reminder_service import pop_due_tasks


def run_due_reminders(app: Flask, horizon_minutes: int = 60) -> int:
    """Pop due tasks from MinHeapPriorityQueue and emit real-time notifications."""
    with app.app_context():
        due_tasks = pop_due_tasks(
            horizon_minutes=horizon_minutes, now=datetime.now(timezone.utc)
        )
        dispatched = 0
        for task in due_tasks:
            task.reminder_sent = True
            notify_user(
                user_id=task.assigned_to,
                title="Task Due Soon",
                message=f"[{task.priority.upper()}] {task.title}",
                category="task_due",
                link="/tasks",
                commit=False,
            )
            dispatched += 1
        if dispatched:
            db.session.commit()
        return dispatched


def init_scheduler(app: Flask) -> None:
    """Start APScheduler interval job when enabled and not duplicated by reloader."""
    if not app.config.get("SCHEDULER_ENABLED", True):
        return
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return
    if scheduler.running:
        return

    scheduler.add_job(
        id="task_reminder_job",
        func=run_due_reminders,
        args=[app],
        trigger="interval",
        seconds=60,
        replace_existing=True,
    )
    scheduler.start()
