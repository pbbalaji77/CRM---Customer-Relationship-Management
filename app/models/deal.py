"""Deal model for revenue tracking."""

from app.extensions import db
from app.models.base import TimestampMixin, ensure_utc

DEAL_STATUSES = ("Open", "Won", "Lost")


class Deal(TimestampMixin, db.Model):
    """Commercial deal linked to a customer and optional lead."""

    __tablename__ = "deals"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    customer_id = db.Column(
        db.Integer,
        db.ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lead_id = db.Column(
        db.Integer,
        db.ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    value = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    currency = db.Column(db.String(10), nullable=False, default="USD")
    expected_close_date = db.Column(db.Date, nullable=True, index=True)
    probability = db.Column(db.Integer, nullable=False, default=50)
    status = db.Column(db.String(20), nullable=False, default="Open", index=True)
    closed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    customer = db.relationship("Customer", back_populates="deals")
    lead = db.relationship("Lead", back_populates="deals")
    owner = db.relationship("User", back_populates="deals", foreign_keys=[owner_id])

    def to_dict(self) -> dict:
        """Serialize deal record."""
        return {
            "id": self.id,
            "title": self.title,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "lead_id": self.lead_id,
            "owner_id": self.owner_id,
            "owner_name": self.owner.name if self.owner else None,
            "value": float(self.value) if self.value is not None else 0.0,
            "currency": self.currency,
            "expected_close_date": (
                self.expected_close_date.isoformat()
                if self.expected_close_date
                else None
            ),
            "probability": self.probability,
            "status": self.status,
            "closed_at": (
                ensure_utc(self.closed_at).isoformat() if self.closed_at else None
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
        return f"<Deal {self.id} {self.title} ({self.status})>"
