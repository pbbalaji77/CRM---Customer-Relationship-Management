"""Task model for follow-ups and scheduled reminders."""

from app.extensions import db
from app.models.base import TimestampMixin, ensure_utc

TASK_PRIORITIES = ("low", "medium", "high", "urgent")
TASK_STATUSES = ("pending", "in_progress", "completed", "cancelled")


class Task(TimestampMixin, db.Model):
    """Assigned task with due date, priority, and reminder state."""

    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    assigned_to = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    due_date = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    priority = db.Column(db.String(20), nullable=False, default="medium", index=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    reminder_sent = db.Column(db.Boolean, nullable=False, default=False)

    customer = db.relationship("Customer", back_populates="tasks")
    assignee = db.relationship(
        "User", back_populates="assigned_tasks", foreign_keys=[assigned_to]
    )
    creator = db.relationship("User", foreign_keys=[created_by])

    def to_dict(self) -> dict:
        """Serialize task record."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "assigned_to": self.assigned_to,
            "assignee_name": self.assignee.name if self.assignee else None,
            "created_by": self.created_by,
            "due_date": (
                ensure_utc(self.due_date).isoformat() if self.due_date else None
            ),
            "priority": self.priority,
            "status": self.status,
            "reminder_sent": self.reminder_sent,
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
            "updated_at": (
                ensure_utc(self.updated_at).isoformat() if self.updated_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<Task {self.id} {self.title} [{self.status}]>"
