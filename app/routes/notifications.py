"""Web and API routes for real-time persistent Notifications."""

from flask import Blueprint as FlaskBlueprint
from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_smorest import Blueprint

from app.services.exceptions import ServiceError
from app.services.notification_service import (
    get_unread_count,
    list_notifications,
    mark_all_notifications_read,
    mark_notification_read,
)
from app.utils.responses import api_error, api_success, pagination_meta

notifications_bp = FlaskBlueprint("notifications", __name__, url_prefix="/notifications")

api_notifications_blp = Blueprint(
    "api_notifications",
    __name__,
    url_prefix="/api/v1/notifications",
    description="Persistent user notification endpoints",
)


@notifications_bp.get("")
@login_required
def index():
    """Notification center page."""
    page = max(1, request.args.get("page", 1, type=int))
    pagination = list_notifications(current_user, page=page, per_page=25)
    return render_template(
        "notifications/index.html",
        notifications=pagination.items,
        pagination=pagination,
        unread_count=get_unread_count(current_user),
    )


@notifications_bp.post("/<int:notification_id>/read")
@login_required
def mark_read(notification_id: int):
    """Mark one notification read from UI."""
    try:
        mark_notification_read(current_user, notification_id)
    except ServiceError as err:
        flash(err.message, "danger")
    return redirect(url_for("notifications.index"))


@notifications_bp.post("/read-all")
@login_required
def mark_all_read():
    """Mark all user notifications read from UI."""
    mark_all_notifications_read(current_user)
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications.index"))


@api_notifications_blp.route("", methods=["GET"])
@login_required
def api_list_notifications():
    """List current user's notifications with unread count in meta."""
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 20, type=int)))
    unread_only = request.args.get("unread_only", "false").lower() == "true"

    pagination = list_notifications(
        current_user, page=page, per_page=per_page, unread_only=unread_only
    )
    meta = pagination_meta(pagination.page, pagination.per_page, pagination.total)
    meta["unread_count"] = get_unread_count(current_user)
    return api_success(
        data=[n.to_dict() for n in pagination.items],
        meta=meta,
    )


@api_notifications_blp.route("/<int:notification_id>/read", methods=["PATCH"])
@login_required
def api_mark_read(notification_id: int):
    """Mark a notification as read."""
    try:
        notif = mark_notification_read(current_user, notification_id)
        return api_success(data=notif.to_dict())
    except ServiceError as err:
        return api_error(err.message, status_code=err.status_code)


@api_notifications_blp.route("/read-all", methods=["POST"])
@login_required
def api_mark_all_read():
    """Mark all unread notifications as read."""
    count = mark_all_notifications_read(current_user)
    return api_success(data={"marked_read": count})
