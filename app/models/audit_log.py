"""AuditLog model recording entity changes with before/after snapshots."""

from app.extensions import db
from app.models.base import ensure_utc, utcnow


class AuditLog(db.Model):
    """Immutable audit trail entry for administrative inspection."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action = db.Column(db.String(50), nullable=False, index=True)
    entity_type = db.Column(db.String(50), nullable=False, index=True)
    entity_id = db.Column(db.Integer, nullable=True, index=True)
    before_data = db.Column(db.JSON, nullable=True)
    after_data = db.Column(db.JSON, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    created_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, index=True
    )

    actor = db.relationship("User", foreign_keys=[user_id])

    def to_dict(self) -> dict:
        """Serialize audit log entry."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "actor_name": self.actor.name if self.actor else "System",
            "actor_email": self.actor.email if self.actor else None,
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "before_data": self.before_data,
            "after_data": self.after_data,
            "ip_address": self.ip_address,
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<AuditLog {self.id} {self.action} {self.entity_type}:{self.entity_id}>"
