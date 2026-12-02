"""Customer model with soft-delete and indexed contact fields."""

from app.extensions import db
from app.models.base import SoftDeleteMixin, TimestampMixin, ensure_utc


class Customer(TimestampMixin, SoftDeleteMixin, db.Model):
    """Customer record owned by a sales user."""

    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    phone = db.Column(db.String(40), nullable=True, index=True)
    company = db.Column(db.String(150), nullable=True, index=True)
    city = db.Column(db.String(100), nullable=True, index=True)
    address = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    owner = db.relationship(
        "User", back_populates="customers", foreign_keys=[owner_id]
    )
    leads = db.relationship(
        "Lead",
        back_populates="customer",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    deals = db.relationship(
        "Deal",
        back_populates="customer",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    activities = db.relationship(
        "Activity",
        back_populates="customer",
        lazy="dynamic",
        cascade="all, delete-orphan",
    )
    tasks = db.relationship(
        "Task",
        back_populates="customer",
        lazy="dynamic",
    )

    def to_dict(self) -> dict:
        """Serialize customer record."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "company": self.company,
            "city": self.city,
            "address": self.address,
            "notes": self.notes,
            "owner_id": self.owner_id,
            "owner_name": self.owner.name if self.owner else None,
            "is_deleted": self.is_deleted,
            "deleted_at": (
                ensure_utc(self.deleted_at).isoformat() if self.deleted_at else None
            ),
            "created_at": (
                ensure_utc(self.created_at).isoformat() if self.created_at else None
            ),
            "updated_at": (
                ensure_utc(self.updated_at).isoformat() if self.updated_at else None
            ),
        }

    def __repr__(self) -> str:
        return f"<Customer {self.id} {self.name}>"
