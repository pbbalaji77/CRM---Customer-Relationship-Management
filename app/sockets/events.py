"""Authenticated Socket.IO event handlers using per-user rooms."""

from flask_login import current_user
from flask_socketio import join_room, leave_room

from app.extensions import socketio


def register_socket_handlers() -> None:
    """Register Socket.IO connect/disconnect handlers on the shared extension."""

    @socketio.on("connect")
    def handle_connect():
        if not current_user.is_authenticated:
            return False  # Reject unauthenticated socket connections
        join_room(f"user_{current_user.id}")
        return True

    @socketio.on("disconnect")
    def handle_disconnect():
        if current_user.is_authenticated:
            leave_room(f"user_{current_user.id}")
