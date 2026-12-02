"""Reminder scheduler service powered by MinHeapPriorityQueue."""

from datetime import datetime, timedelta, timezone

from app.dsa import MinHeapPriorityQueue
from app.models.base import ensure_utc
from app.models.task import Task

PRIORITY_RANK = {
    "urgent": 0,
    "high": 1,
    "medium": 2,
    "low": 3,
}


def build_reminder_queue(tasks: list[Task] | None = None) -> MinHeapPriorityQueue[Task]:
    """Build a MinHeapPriorityQueue ordered by (due_timestamp, priority_rank, task_id)."""
    if tasks is None:
        tasks = Task.query.filter(
            Task.status.in_(["pending", "in_progress"]),
            Task.reminder_sent.is_(False),
        ).all()

    queue: MinHeapPriorityQueue[Task] = MinHeapPriorityQueue()
    for task in tasks:
        due = ensure_utc(task.due_date)
        due_ts = due.timestamp() if due else float("inf")
        prio = PRIORITY_RANK.get(task.priority, 4)
        queue.push((due_ts, prio, task.id), task)
    return queue


def pop_due_tasks(
    horizon_minutes: int = 60,
    now: datetime | None = None,
    tasks: list[Task] | None = None,
) -> list[Task]:
    """Pop all pending tasks due on or before (now + horizon_minutes) from the min-heap."""
    current = now or datetime.now(timezone.utc)
    cutoff_ts = (current + timedelta(minutes=horizon_minutes)).timestamp()
    queue = build_reminder_queue(tasks=tasks)

    due_tasks: list[Task] = []
    while queue:
        key, task = queue.peek()
        if key[0] <= cutoff_ts:
            queue.pop()
            due_tasks.append(task)
        else:
            break
    return due_tasks
