"""Lead model representing pipeline opportunities."""

from app.extensions import db
from app.models.base import TimestampMixin, ensure_utc

LEAD_STAGES = ("New", "Contacted", "Qualified", "Proposal", "Won", "Lost")


class Lead(TimestampMixin, db.Model):
    """Sales lead linked to a customer and assigned user."""

    __tablename__ = "leads"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assigned_to = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    stage = db.Column(db.String(30), nullable=False, default="New", index=True)
    source = db.Column(db.String(80), nullable=True)
    estimated_value = db.Column(db.Numeric(12, 2), nullable=True, default=0)
    notes = db.Column(db.Text, nullable=True)

    customer = db.relationship("Customer", back_populates="leads")
    assignee = db.relationship(
        "User", back_populates="leads", foreign_keys=[assigned_to]
    )
    deals = db.relationship("Deal", back_populates="lead", lazy="dynamic")

    def to_dict(self) -> dict:
        """Serialize lead record."""
        return {
            "id": self.id,
            "title": self.title,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "assigned_to": self.assigned_to,
            "assignee_name": self.assignee.name if self.assignee else None,
            "stage": self.stage,
            "source": self.source,
            "estimated_value": (
                float(self.estimated_value)
                if self.estimated_value is not None
                else 0.0
            ),
            "notes": self.notes,
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
            "updated_at": (
                ensure_utc(self.updated_at).isoformat() if self.updated_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<Lead {self.id} {self.title} [{self.stage}]>"
