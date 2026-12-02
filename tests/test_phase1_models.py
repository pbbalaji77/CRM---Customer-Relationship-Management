"""Phase 1 verification tests: app startup, config, models, relationships, and seed."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import inspect

from app.models import (
    Activity,
    AuditLog,
    Customer,
    Deal,
    Lead,
    Notification,
    Task,
    User,
)
from seed import seed_admin, seed_demo_data


def test_health_and_readiness_endpoints(client):
    """Application starts and responds on /health and /ready."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"

    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.get_json()["status"] == "ready"


def test_required_indexes_exist(db):
    """Verify all required database indexes exist on tables."""
    inspector = inspect(db.engine)

    def indexed_columns(table_name: str) -> set[str]:
        cols: set[str] = set()
        for idx in inspector.get_indexes(table_name):
            cols.update(idx.get("column_names", []))
        return cols

    assert "email" in indexed_columns("customers")
    assert "phone" in indexed_columns("customers")
    assert "stage" in indexed_columns("leads")
    assert "assigned_to" in indexed_columns("leads")
    assert "due_date" in indexed_columns("tasks")
    assert "assigned_to" in indexed_columns("tasks")
    assert "user_id" in indexed_columns("notifications")


def test_user_password_hashing_and_lockout(db):
    """Verify bcrypt password verification and account lockout logic."""
    user = User(name="Test", email="lock@test.local", role="executive")
    user.set_password("StrongPass@123")
    db.session.add(user)
    db.session.commit()

    assert user.password_hash.startswith("$2b$") or user.password_hash.startswith("$2a$")
    assert user.check_password("StrongPass@123") is True
    assert user.check_password("WrongPassword") is False
    assert user.is_locked() is False

    for _ in range(5):
        user.register_failed_login(max_attempts=5, lockout_minutes=15)
    assert user.is_locked() is True

    user.reset_failed_logins()
    assert user.is_locked() is False
    assert user.failed_login_attempts == 0


def test_crm_models_and_relationships(db, manager_user, executive_user):
    """Verify Customer, Lead, Deal, Activity, Task, Notification, AuditLog creation."""
    assert executive_user.id in manager_user.get_team_user_ids()

    customer = Customer(
        name="Acme Buyer",
        email="buyer@acme.test",
        phone="+1-555-0100",
        company="Acme Corp",
        city="New York",
        owner_id=executive_user.id,
    )
    db.session.add(customer)
    db.session.flush()

    lead = Lead(
        title="Acme Enterprise",
        customer_id=customer.id,
        assigned_to=executive_user.id,
        stage="New",
        estimated_value=25000,
    )
    db.session.add(lead)
    db.session.flush()

    deal = Deal(
        title="Acme Annual License",
        customer_id=customer.id,
        lead_id=lead.id,
        owner_id=executive_user.id,
        value=25000,
        currency="USD",
        probability=75,
        status="Open",
    )
    db.session.add(deal)

    activity = Activity(
        customer_id=customer.id,
        user_id=executive_user.id,
        activity_type="call",
        subject="Intro call",
        description="Discussed requirements.",
    )
    db.session.add(activity)

    task = Task(
        title="Send contract",
        customer_id=customer.id,
        assigned_to=executive_user.id,
        created_by=manager_user.id,
        due_date=datetime.now(timezone.utc) + timedelta(days=1),
        priority="high",
        status="pending",
    )
    db.session.add(task)

    notif = Notification(
        user_id=executive_user.id,
        title="New Lead",
        message="You were assigned Acme Enterprise",
        category="lead_assigned",
    )
    db.session.add(notif)

    audit = AuditLog(
        user_id=manager_user.id,
        action="CREATE",
        entity_type="Customer",
        entity_id=customer.id,
        after_data={"name": customer.name},
    )
    db.session.add(audit)
    db.session.commit()

    assert customer.leads.count() == 1
    assert customer.deals.count() == 1
    assert customer.activities.count() == 1
    assert executive_user.assigned_tasks.count() == 1
    assert executive_user.notifications.count() == 1

    customer.soft_delete()
    db.session.commit()
    assert customer.is_deleted is True
    assert customer.deleted_at is not None


def test_seed_admin_and_demo_data(app, db):
    """Verify seed_admin and seed_demo_data run cleanly."""
    admin = seed_admin()
    assert admin.role == "admin"
    summary = seed_demo_data(count=6)
    assert summary["customers"] == 6
    assert summary["leads"] == 6
    assert summary["deals"] == 6
    assert summary["tasks"] == 6
