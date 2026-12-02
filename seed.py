"""Database seeding CLI command and standalone script."""

import os
from datetime import date, datetime, timedelta, timezone

import click
from faker import Faker

from app.extensions import db
from app.models import Activity, Customer, Deal, Lead, Notification, Task, User


def seed_admin() -> User:
    """Create or retrieve the default admin user from environment variables."""
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@crm.local").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin@123456!")
    admin_name = os.environ.get("ADMIN_NAME", "System Administrator")

    admin = User.query.filter_by(email=admin_email).first()
    if admin is None:
        admin = User(
            name=admin_name,
            email=admin_email,
            role="admin",
            is_active=True,
        )
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.commit()
    return admin


def seed_demo_data(count: int = 25) -> dict[str, int]:
    """Populate realistic demo users, customers, leads, deals, activities, and tasks."""
    fake = Faker()
    Faker.seed(42)

    admin = seed_admin()

    # Create demo managers and executives if they do not exist
    manager = User.query.filter_by(email="manager@crm.local").first()
    if not manager:
        manager = User(
            name="Maya Patel",
            email="manager@crm.local",
            role="manager",
            is_active=True,
        )
        manager.set_password("Manager@123!")
        db.session.add(manager)
        db.session.flush()

    executives: list[User] = []
    exec_specs = [
        ("Alex Rivera", "alex@crm.local"),
        ("Jordan Chen", "jordan@crm.local"),
        ("Samira Khan", "samira@crm.local"),
    ]
    for name, email in exec_specs:
        user = User.query.filter_by(email=email).first()
        if not user:
            user = User(
                name=name,
                email=email,
                role="executive",
                manager_id=manager.id,
                is_active=True,
            )
            user.set_password("Exec@123!")
            db.session.add(user)
            db.session.flush()
        executives.append(user)

    if Customer.query.count() > 0:
        db.session.commit()
        return {"users": User.query.count(), "customers": Customer.query.count()}

    owners = [manager] + executives
    cities = ["New York", "San Francisco", "Austin", "Chicago", "London", "Toronto"]
    stages = ["New", "Contacted", "Qualified", "Proposal", "Won", "Lost"]
    sources = ["Website", "Referral", "LinkedIn", "Conference", "Inbound Email"]
    activity_types = ["call", "meeting", "email", "note"]
    priorities = ["low", "medium", "high", "urgent"]

    customers: list[Customer] = []
    for idx in range(count):
        owner = owners[idx % len(owners)]
        customer = Customer(
            name=fake.name(),
            email=fake.unique.company_email(),
            phone=fake.numerify("+1-555-###-####"),
            company=fake.company(),
            city=cities[idx % len(cities)],
            address=fake.street_address(),
            notes=fake.sentence(nb_words=10),
            owner_id=owner.id,
        )
        db.session.add(customer)
        customers.append(customer)
    db.session.flush()

    now = datetime.now(timezone.utc)
    for idx, customer in enumerate(customers):
        owner = owners[idx % len(owners)]
        stage = stages[idx % len(stages)]
        lead = Lead(
            title=f"{customer.company} - Expansion",
            customer_id=customer.id,
            assigned_to=owner.id,
            stage=stage,
            source=sources[idx % len(sources)],
            estimated_value=round(fake.pyfloat(min_value=5000, max_value=85000), 2),
            notes=fake.sentence(nb_words=8),
        )
        db.session.add(lead)
        db.session.flush()

        status = "Won" if stage == "Won" else ("Lost" if stage == "Lost" else "Open")
        closed_at = (
            now - timedelta(days=(idx % 5) * 28 + 3) if status != "Open" else None
        )
        deal = Deal(
            title=f"{customer.company} Annual Plan",
            customer_id=customer.id,
            lead_id=lead.id,
            owner_id=owner.id,
            value=round(fake.pyfloat(min_value=8000, max_value=120000), 2),
            currency="USD",
            expected_close_date=date.today() + timedelta(days=(idx % 45) + 5),
            probability=100 if status == "Won" else (0 if status == "Lost" else 60),
            status=status,
            closed_at=closed_at,
        )
        db.session.add(deal)

        act = Activity(
            customer_id=customer.id,
            user_id=owner.id,
            activity_type=activity_types[idx % len(activity_types)],
            subject=f"Discovery {activity_types[idx % len(activity_types)]} with {customer.name}",
            description=fake.paragraph(nb_sentences=2),
            occurred_at=now - timedelta(days=idx % 14),
        )
        db.session.add(act)

        task = Task(
            title=f"Follow up with {customer.name}",
            description=f"Send updated proposal to {customer.company}",
            customer_id=customer.id,
            assigned_to=owner.id,
            created_by=admin.id,
            due_date=now + timedelta(hours=(idx % 72) - 4),
            priority=priorities[idx % len(priorities)],
            status="completed" if idx % 6 == 0 else "pending",
        )
        db.session.add(task)

    db.session.add(
        Notification(
            user_id=admin.id,
            title="Welcome to CRM Pro",
            message="Database seeded with initial demo records.",
            category="info",
            link="/dashboard",
        )
    )
    db.session.commit()
    return {
        "users": User.query.count(),
        "customers": Customer.query.count(),
        "leads": Lead.query.count(),
        "deals": Deal.query.count(),
        "tasks": Task.query.count(),
    }


def register_cli_commands(app) -> None:
    """Register Flask CLI commands for database seeding."""

    @app.cli.command("seed")
    @click.option("--demo", is_flag=True, help="Also create demo CRM data with Faker.")
    @click.option("--count", default=25, show_default=True, help="Demo customer count.")
    def seed_command(demo: bool, count: int) -> None:
        """Seed admin user and optional demo records."""
        admin = seed_admin()
        click.echo(f"Admin ensured: {admin.email}")
        if demo:
            summary = seed_demo_data(count=count)
            click.echo(f"Demo data seeded: {summary}")
