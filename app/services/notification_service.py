"""Notification persistence and real-time Socket.IO dispatch service."""

from app.extensions import db, socketio
from app.models.notification import Notification
from app.models.user import User
from app.services.exceptions import ServiceError


def notify_user(
    user_id: int,
    title: str,
    message: str,
    category: str = "info",
    link: str | None = None,
    commit: bool = True,
) -> Notification:
    """Persist a notification in DB and emit it to the user's Socket.IO room."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        link=link,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    else:
        db.session.flush()

    payload = notif.to_dict()
    try:
        socketio.emit("notification", payload, to=f"user_{user_id}")
    except Exception:
        pass  # Do not fail DB transaction if socket transport has no active clients
    return notif


def get_unread_count(user: User) -> int:
    """Return count of unread notifications for user."""
    return Notification.query.filter_by(user_id=user.id, is_read=False).count()


def list_notifications(
    user: User, page: int = 1, per_page: int = 20, unread_only: bool = False
):
    """List paginated notifications belonging to the user."""
    query = Notification.query.filter_by(user_id=user.id)
    if unread_only:
        query = query.filter_by(is_read=False)
    return query.order_by(Notification.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )


def mark_notification_read(user: User, notification_id: int) -> Notification:
    """Mark a single notification as read (ownership enforced)."""
    notif = db.session.get(Notification, notification_id)
    if not notif:
        raise ServiceError("Notification not found.", status_code=404)
    if notif.user_id != user.id:
        raise ServiceError("Forbidden.", status_code=403)
    notif.is_read = True
    db.session.commit()
    return notif


def mark_all_notifications_read(user: User) -> int:
    """Mark all unread notifications for the user as read."""
    updated = (
        Notification.query.filter_by(user_id=user.id, is_read=False)
        .update({"is_read": True})
    )
    db.session.commit()
    return updated
