"""Web routes for Task management."""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from marshmallow import ValidationError

from app.models import TASK_PRIORITIES, TASK_STATUSES, User
from app.schemas.crm import TaskCreateSchema
from app.services.activity_task_service import create_task, list_tasks, update_task
from app.services.customer_service import list_customers
from app.services.exceptions import ServiceError
from app.utils.decorators import accessible_owner_ids

tasks_bp = Blueprint("tasks", __name__, url_prefix="/tasks")


@tasks_bp.get("")
@login_required
def index():
    """Render role-scoped task list."""
    page = max(1, request.args.get("page", 1, type=int))
    status = request.args.get("status") or None
    priority = request.args.get("priority") or None
    pagination = list_tasks(
        current_user, page=page, per_page=25, status=status, priority=priority
    )
    customers = list_customers(current_user, page=1, per_page=200).items
    ids = accessible_owner_ids(current_user)
    users_q = User.query.filter_by(is_active=True)
    if ids is not None:
        users_q = users_q.filter(User.id.in_(ids))
    assignees = users_q.order_by(User.name).all()

    return render_template(
        "tasks/index.html",
        tasks=pagination.items,
        pagination=pagination,
        priorities=TASK_PRIORITIES,
        statuses=TASK_STATUSES,
        status_filter=status,
        priority_filter=priority,
        customers=customers,
        assignees=assignees,
    )


@tasks_bp.post("/create")
@login_required
def create():
    """Create a task from UI."""
    schema = TaskCreateSchema()
    raw_customer = request.form.get("customer_id")
    raw_assignee = request.form.get("assigned_to")
    try:
        payload = schema.load(
            {
                "title": request.form.get("title", ""),
                "description": request.form.get("description") or None,
                "customer_id": int(raw_customer) if raw_customer else None,
                "assigned_to": int(raw_assignee) if raw_assignee else current_user.id,
                "due_date": request.form.get("due_date", ""),
                "priority": request.form.get("priority", "medium"),
                "status": "pending",
            }
        )
        create_task(current_user, payload)
        flash("Task created.", "success")
    except (ValidationError, ValueError) as err:
        flash(str(err), "danger")
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("tasks.index"))


@tasks_bp.post("/<int:task_id>/status")
@login_required
def update_status(task_id: int):
    """Update task status from UI."""
    new_status = request.form.get("status", "completed")
    try:
        update_task(current_user, task_id, {"status": new_status})
        flash("Task status updated.", "success")
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("tasks.index"))
