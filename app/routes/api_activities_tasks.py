"""REST API v1 Activity and Task endpoints."""

from flask import request
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.schemas.crm import ActivityCreateSchema, TaskCreateSchema, TaskUpdateSchema
from app.services.activity_task_service import (
    create_activity,
    create_task,
    delete_task,
    list_activities,
    list_tasks,
    update_task,
)
from app.services.exceptions import ServiceError
from app.utils.responses import api_error, api_success, pagination_meta

api_activities_blp = Blueprint(
    "api_activities",
    __name__,
    url_prefix="/api/v1/activities",
    description="Customer interaction activity endpoints",
)

api_tasks_blp = Blueprint(
    "api_tasks",
    __name__,
    url_prefix="/api/v1/tasks",
    description="Task and reminder endpoints",
)


@api_activities_blp.route("", methods=["GET"])
@login_required
def api_list_activities():
    """List customer activities."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 25, type=int)))
    customer_id = request.args.get("customer_id", type=int)
    activity_type = request.args.get("activity_type") or None

    pagination = list_activities(
        current_user,
        page=page,
        per_page=per_page,
        customer_id=customer_id,
        activity_type=activity_type,
    )
    return api_success(
        data=[a.to_dict() for a in pagination.items],
        meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
    )


@api_activities_blp.route("", methods=["POST"])
@login_required
@api_activities_blp.arguments(ActivityCreateSchema)
def api_create_activity(payload):
    """Log an interaction activity."""
    try:
        activity = create_activity(current_user, payload)
        return api_success(data=activity.to_dict(), status_code=201)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_tasks_blp.route("", methods=["GET"])
@login_required
def api_list_tasks():
    """List role-scoped tasks."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 25, type=int)))
    status = request.args.get("status") or None
    priority = request.args.get("priority") or None

    pagination = list_tasks(
        current_user, page=page, per_page=per_page, status=status, priority=priority
    )
    return api_success(
        data=[t.to_dict() for t in pagination.items],
        meta=pagination_meta(pagination.page, pagination.per_page, pagination.total),
    )


@api_tasks_blp.route("", methods=["POST"])
@login_required
@api_tasks_blp.arguments(TaskCreateSchema)
def api_create_task(payload):
    """Create a task."""
    try:
        task = create_task(current_user, payload)
        return api_success(data=task.to_dict(), status_code=201)
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_tasks_blp.route("/<int:task_id>", methods=["PATCH"])
@login_required
@api_tasks_blp.arguments(TaskUpdateSchema)
def api_update_task(payload, task_id: int):
    """Update a task."""
    try:
        task = update_task(current_user, task_id, payload)
        return api_success(data=task.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_tasks_blp.route("/<int:task_id>", methods=["DELETE"])
@login_required
def api_delete_task(task_id: int):
    """Delete a task."""
    try:
        delete_task(current_user, task_id)
        return api_success(data={"deleted": True, "id": task_id})
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)
