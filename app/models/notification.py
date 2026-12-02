"""Notification model for persistent real-time user alerts."""

from app.extensions import db
from app.models.base import TimestampMixin, ensure_utc


class Notification(TimestampMixin, db.Model):
    """Persistent user notification emitted over Socket.IO."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, default="info")
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    link = db.Column(db.String(255), nullable=True)

    user = db.relationship("User", back_populates="notifications")

    def to_dict(self) -> dict:
        """Serialize notification record."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "title": self.title,
            "message": self.message,
            "category": self.category,
            "is_read": self.is_read,
            "link": self.link,
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<Notification {self.id} user={self.user_id} read={self.is_read}>"
