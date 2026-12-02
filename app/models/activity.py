"""Activity model for customer interaction timeline."""

from app.extensions import db
from app.models.base import TimestampMixin, ensure_utc, utcnow

ACTIVITY_TYPES = ("call", "meeting", "email", "note")


class Activity(TimestampMixin, db.Model):
    """Customer interaction activity (call, meeting, email, or note)."""

    __tablename__ = "activities"

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    activity_type = db.Column(db.String(30), nullable=False, index=True)
    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    occurred_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    customer = db.relationship("Customer", back_populates="activities")
    user = db.relationship(
        "User", back_populates="activities", foreign_keys=[user_id]
    )

    def to_dict(self) -> dict:
        """Serialize activity record."""
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else None,
            "activity_type": self.activity_type,
            "subject": self.subject,
            "description": self.description,
            "occurred_at": (
                ensure_utc(self.occurred_at).isoformat() if self.occurred_at else None
            ),
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
            "updated_at": (
                ensure_utc(self.updated_at).isoformat() if self.updated_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<Activity {self.id} {self.activity_type}: {self.subject}>"
