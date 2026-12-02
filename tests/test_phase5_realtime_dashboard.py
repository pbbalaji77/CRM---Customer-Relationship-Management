"""Phase 5 tests: Socket.IO auth & rooms, task reminder scheduler, notifications, and dashboard."""

from datetime import datetime, timedelta, timezone

from app.extensions import socketio
from app.models import Notification, Task
from app.tasks.scheduler import run_due_reminders


def test_socketio_auth_and_per_user_room_notification(
    app, client, executive_user, other_executive_user, login_as
):
    """Unauthenticated sockets are rejected; authenticated clients receive room events."""
    anon_socket = socketio.test_client(app)
    assert anon_socket.is_connected() is False

    login_as(executive_user.email, "ExecPass@123!")
    auth_socket = socketio.test_client(app, flask_test_client=client)
    assert auth_socket.is_connected() is True

    # Creating a lead assigned to executive_user triggers persistent notification + socket emit
    cust = client.post(
        "/api/v1/customers",
        json={"name": "Socket Client", "email": "socket@client.test"},
    ).get_json()["data"]
    client.post(
        "/api/v1/leads",
        json={"title": "Live Lead", "customer_id": cust["id"], "assigned_to": executive_user.id},
    )

    received = auth_socket.get_received()
    events = [item for item in received if item["name"] == "notification"]
    assert len(events) >= 1
    assert events[-1]["args"][0]["category"] == "lead_assigned"

    # Notification persisted and mark-as-read works
    notifs = client.get("/api/v1/notifications").get_json()
    assert notifs["meta"]["unread_count"] >= 1
    nid = notifs["data"][0]["id"]

    read_resp = client.patch(f"/api/v1/notifications/{nid}/read")
    assert read_resp.status_code == 200
    assert read_resp.get_json()["data"]["is_read"] is True

    # Other user cannot mark executive_user's notification as read
    client.post("/auth/logout")
    login_as(other_executive_user.email, "ExecPass@123!")
    assert client.patch(f"/api/v1/notifications/{nid}/read").status_code == 403


def test_scheduler_dispatches_due_task_reminders_and_deal_won(
    app, db, client, executive_user, login_as
):
    """Verify APScheduler job pops due tasks via min-heap and deal won emits notification."""
    now = datetime.now(timezone.utc)
    due_task = Task(
        title="Call CEO before noon",
        assigned_to=executive_user.id,
        due_date=now + timedelta(minutes=10),
        priority="urgent",
        status="pending",
    )
    db.session.add(due_task)
    db.session.commit()

    count = run_due_reminders(app, horizon_minutes=60)
    assert count == 1
    assert db.session.get(Task, due_task.id).reminder_sent is True
    assert Notification.query.filter_by(
        user_id=executive_user.id, category="task_due"
    ).count() == 1

    # Second run does not duplicate
    assert run_due_reminders(app, horizon_minutes=60) == 0

    # Deal won notification
    login_as(executive_user.email, "ExecPass@123!")
    cust = client.post(
        "/api/v1/customers",
        json={"name": "Big Deal Inc", "email": "big@deal.test"},
    ).get_json()["data"]
    client.post(
        "/api/v1/deals",
        json={
            "title": "Annual Enterprise",
            "customer_id": cust["id"],
            "value": 99000,
            "status": "Won",
        },
    )
    assert Notification.query.filter_by(
        user_id=executive_user.id, category="deal_won"
    ).count() == 1


def test_role_aware_dashboard_api_and_ui(
    client, admin_user, executive_user, other_executive_user, login_as
):
    """Dashboard returns role-scoped metrics and renders HTML cleanly."""
    login_as(executive_user.email, "ExecPass@123!")
    cust = client.post(
        "/api/v1/customers",
        json={"name": "Dash Co", "email": "dash@co.test"},
    ).get_json()["data"]
    client.post(
        "/api/v1/deals",
        json={"title": "Dash Deal", "customer_id": cust["id"], "value": 5000, "status": "Won"},
    )

    exec_dash = client.get("/api/v1/dashboard").get_json()["data"]
    assert exec_dash["total_customers"] == 1
    assert exec_dash["total_won_revenue"] == 5000.0
    assert client.get("/dashboard").status_code == 200

    # Other executive sees 0
    client.post("/auth/logout")
    login_as(other_executive_user.email, "ExecPass@123!")
    other_dash = client.get("/api/v1/dashboard").get_json()["data"]
    assert other_dash["total_customers"] == 0
    assert other_dash["total_won_revenue"] == 0.0

    # Admin sees all
    client.post("/auth/logout")
    login_as(admin_user.email, "AdminPass@123!")
    admin_dash = client.get("/api/v1/dashboard").get_json()["data"]
    assert admin_dash["total_customers"] == 1
    assert admin_dash["total_won_revenue"] == 5000.0
