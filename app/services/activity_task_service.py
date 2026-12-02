"""Activity timeline and task management services."""

from app.extensions import db
from app.models.activity import Activity
from app.models.base import utcnow
from app.models.customer import Customer
from app.models.task import Task
from app.models.user import User
from app.services.audit_service import record_audit
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids, can_access_owner_id
from app.utils.security import sanitize_text


def list_activities(
    user: User,
    page: int = 1,
    per_page: int = 25,
    customer_id: int | None = None,
    activity_type: str | None = None,
):
    """List chronological activities scoped to user permissions."""
    query = Activity.query.join(Customer).filter(Customer.is_deleted.is_(False))
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Customer.owner_id.in_(visible))
    if customer_id is not None:
        query = query.filter(Activity.customer_id == customer_id)
    if activity_type:
        query = query.filter(Activity.activity_type == activity_type)
    return query.order_by(Activity.occurred_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def create_activity(user: User, data: dict) -> Activity:
    """Log a customer interaction activity."""
    customer = Customer.query.filter_by(
        id=data["customer_id"], is_deleted=False
    ).first()
    if not customer:
        raise ServiceError("Customer not found.", status_code=404)
    if not can_access_owner_id(user, customer.owner_id):
        raise ServiceError("Forbidden customer reference.", status_code=403)

    activity = Activity(
        customer_id=customer.id,
        user_id=user.id,
        activity_type=data["activity_type"],
        subject=sanitize_text(data["subject"]),
        description=sanitize_text(data.get("description")),
        occurred_at=data.get("occurred_at") or utcnow(),
    )
    db.session.add(activity)
    db.session.flush()
    record_audit(
        action="CREATE",
        entity_type="Activity",
        entity_id=activity.id,
        after_data=activity.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    return activity


def list_tasks(
    user: User,
    page: int = 1,
    per_page: int = 25,
    status: str | None = None,
    priority: str | None = None,
):
    """List tasks: executives see their own; managers see their team's; admins see all."""
    query = Task.query
    visible = accessible_owner_ids(user)
    if visible is not None:
        query = query.filter(Task.assigned_to.in_(visible))
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    return query.order_by(Task.due_date.asc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def get_task_for_user(user: User, task_id: int) -> Task:
    """Fetch a task and enforce role-based access."""
    task = db.session.get(Task, task_id)
    if not task:
        raise ServiceError("Task not found.", status_code=404)
    if not can_access_owner_id(user, task.assigned_to):
        raise ServiceError("You do not have access to this task.", status_code=403)
    return task


def create_task(user: User, data: dict) -> Task:
    """Create a task with due date, priority, and assignee validation."""
    assigned_to = data.get("assigned_to") or user.id
    if user.is_executive and assigned_to != user.id:
        raise ServiceError("Executives can only create tasks for themselves.", status_code=403)
    if user.is_manager and assigned_to not in set(user.get_team_user_ids()):
        raise ServiceError("Managers can only assign tasks to their team.", status_code=403)

    if data.get("customer_id") is not None:
        customer = Customer.query.filter_by(
            id=data["customer_id"], is_deleted=False
        ).first()
        if not customer:
            raise ServiceError("Customer not found.", status_code=404)
        if not can_access_owner_id(user, customer.owner_id):
            raise ServiceError("Forbidden customer reference.", status_code=403)

    task = Task(
        title=sanitize_text(data["title"]),
        description=sanitize_text(data.get("description")),
        customer_id=data.get("customer_id"),
        assigned_to=assigned_to,
        created_by=user.id,
        due_date=data["due_date"],
        priority=data.get("priority", "medium"),
        status=data.get("status", "pending"),
    )
    db.session.add(task)
    db.session.flush()
    record_audit(
        action="CREATE",
        entity_type="Task",
        entity_id=task.id,
        after_data=task.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    return task


def update_task(user: User, task_id: int, data: dict) -> Task:
    """Update a task's status, priority, due date, or assignee."""
    task = get_task_for_user(user, task_id)
    before = task.to_dict()

    if "title" in data:
        task.title = sanitize_text(data["title"])
    if "description" in data:
        task.description = sanitize_text(data["description"])
    if "priority" in data:
        task.priority = data["priority"]
    if "status" in data:
        task.status = data["status"]
    if "due_date" in data:
        task.due_date = data["due_date"]
        task.reminder_sent = False
    if "assigned_to" in data:
        if user.is_executive and data["assigned_to"] != user.id:
            raise ServiceError("Executives cannot reassign tasks.", status_code=403)
        if user.is_manager and data["assigned_to"] not in set(user.get_team_user_ids()):
            raise ServiceError("Managers cannot assign outside their team.", status_code=403)
        task.assigned_to = data["assigned_to"]

    record_audit(
        action="UPDATE",
        entity_type="Task",
        entity_id=task.id,
        before_data=before,
        after_data=task.to_dict(),
        user_id=user.id,
    )
    db.session.commit()
    return task


def delete_task(user: User, task_id: int) -> None:
    """Delete a task record."""
    task = get_task_for_user(user, task_id)
    before = task.to_dict()
    record_audit(
        action="DELETE",
        entity_type="Task",
        entity_id=task.id,
        before_data=before,
        user_id=user.id,
    )
    db.session.delete(task)
    db.session.commit()
