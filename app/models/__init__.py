"""SQLAlchemy model registry."""

from app.models.activity import ACTIVITY_TYPES, Activity
from app.models.audit_log import AuditLog
from app.models.customer import Customer
from app.models.deal import DEAL_STATUSES, Deal
from app.models.lead import LEAD_STAGES, Lead
from app.models.notification import Notification
from app.models.task import TASK_PRIORITIES, TASK_STATUSES, Task
from app.models.user import USER_ROLES, User

__all__ = [
    "USER_ROLES",
    "LEAD_STAGES",
    "DEAL_STATUSES",
    "ACTIVITY_TYPES",
    "TASK_PRIORITIES",
    "TASK_STATUSES",
    "User",
    "Customer",
    "Lead",
    "Deal",
    "Activity",
    "Task",
    "Notification",
    "AuditLog",
]
