"""Phase 3 tests: Customers, Leads state machine, Deals, Activities, Tasks, and RBAC."""

import io
from datetime import datetime, timedelta, timezone


def test_customer_crud_duplicate_soft_delete_and_rbac(
    client, executive_user, other_executive_user, manager_user, login_as
):
    """Test Customer CRUD, duplicate email/phone detection, soft delete, and RBAC isolation."""
    login_as(executive_user.email, "ExecPass@123!")

    # Create
    c1 = client.post(
        "/api/v1/customers",
        json={
            "name": "Alice Smith",
            "email": "alice@client.test",
            "phone": "+1-555-123-4567",
            "company": "Alice Co",
            "city": "Boston",
        },
    )
    assert c1.status_code == 201
    cid = c1.get_json()["data"]["id"]

    # Duplicate email -> 409
    dup_email = client.post(
        "/api/v1/customers",
        json={"name": "Alice Two", "email": "alice@client.test"},
    )
    assert dup_email.status_code == 409

    # Duplicate normalized phone -> 409
    dup_phone = client.post(
        "/api/v1/customers",
        json={
            "name": "Bob Phone",
            "email": "bob@client.test",
            "phone": "15551234567",
        },
    )
    assert dup_phone.status_code == 409

    # Search, filter, pagination
    listed = client.get("/api/v1/customers?q=Alice&city=Boston&page=1&per_page=10")
    assert listed.status_code == 200
    assert listed.get_json()["meta"]["total"] == 1

    # Other executive CANNOT access executive_user's customer
    client.post("/auth/logout")
    login_as(other_executive_user.email, "ExecPass@123!")
    forbidden = client.get(f"/api/v1/customers/{cid}")
    assert forbidden.status_code == 403

    # Manager CAN access executive_user's team customer
    client.post("/auth/logout")
    login_as(manager_user.email, "ManagerPass@123!")
    mgr_get = client.get(f"/api/v1/customers/{cid}")
    assert mgr_get.status_code == 200

    # Soft delete and restore
    deleted = client.delete(f"/api/v1/customers/{cid}")
    assert deleted.status_code == 200
    assert deleted.get_json()["data"]["is_deleted"] is True
    assert client.get(f"/api/v1/customers/{cid}").status_code == 404

    restored = client.post(f"/api/v1/customers/{cid}/restore")
    assert restored.status_code == 200
    assert restored.get_json()["data"]["is_deleted"] is False


def test_customer_csv_import_and_export(client, executive_user, login_as):
    """Test CSV import (skipping duplicates) and CSV export."""
    login_as(executive_user.email, "ExecPass@123!")

    csv_content = (
        "name,email,phone,company,city\n"
        "Charlie Day,charlie@day.test,+1-555-888-0001,Paddys,Philadelphia\n"
        "Charlie Dup,charlie@day.test,+1-555-888-0002,Paddys,Philadelphia\n"
        "Dana Scully,dana@fbi.test,+1-555-888-0003,FBI,DC\n"
    )
    resp = client.post(
        "/api/v1/customers/import",
        data={"file": (io.BytesIO(csv_content.encode("utf-8")), "import.csv")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 200
    summary = resp.get_json()["data"]
    assert summary["created"] == 2
    assert summary["skipped"] == 1

    export = client.get("/api/v1/customers/export")
    assert export.status_code == 200
    assert b"charlie@day.test" in export.data
    assert b"dana@fbi.test" in export.data


def test_lead_stage_state_machine_and_kanban_ui(client, executive_user, login_as):
    """Test valid and invalid Lead stage transitions and Kanban board route."""
    login_as(executive_user.email, "ExecPass@123!")

    cust = client.post(
        "/api/v1/customers",
        json={"name": "Lead Buyer", "email": "lead@buyer.test"},
    ).get_json()["data"]

    lead = client.post(
        "/api/v1/leads",
        json={
            "title": "Q4 Rollout",
            "customer_id": cust["id"],
            "estimated_value": 15000,
        },
    ).get_json()["data"]
    assert lead["stage"] == "New"

    # Invalid jump New -> Won must fail with 422
    invalid = client.patch(
        f"/api/v1/leads/{lead['id']}/stage", json={"stage": "Won"}
    )
    assert invalid.status_code == 422

    # Valid progression New -> Contacted -> Qualified -> Proposal -> Won
    for stage in ("Contacted", "Qualified", "Proposal", "Won"):
        ok = client.patch(
            f"/api/v1/leads/{lead['id']}/stage", json={"stage": stage}
        )
        assert ok.status_code == 200
        assert ok.get_json()["data"]["stage"] == stage

    board = client.get("/leads")
    assert board.status_code == 200
    assert b"Q4 Rollout" in board.data


def test_deals_activities_and_task_scoping(
    client, executive_user, other_executive_user, manager_user, login_as
):
    """Test Deal lifecycle, Activity timeline, and role-scoped Tasks."""
    login_as(executive_user.email, "ExecPass@123!")
    cust = client.post(
        "/api/v1/customers",
        json={"name": "Deal Corp", "email": "deal@corp.test"},
    ).get_json()["data"]

    deal = client.post(
        "/api/v1/deals",
        json={
            "title": "Enterprise Seat Pack",
            "customer_id": cust["id"],
            "value": 42000,
            "currency": "USD",
            "probability": 60,
        },
    )
    assert deal.status_code == 201
    deal_id = deal.get_json()["data"]["id"]

    won = client.patch(f"/api/v1/deals/{deal_id}", json={"status": "Won"})
    assert won.status_code == 200
    assert won.get_json()["data"]["closed_at"] is not None

    act = client.post(
        "/api/v1/activities",
        json={
            "customer_id": cust["id"],
            "activity_type": "meeting",
            "subject": "Contract signing",
            "description": "Signed master service agreement.",
        },
    )
    assert act.status_code == 201

    due = (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()
    task = client.post(
        "/api/v1/tasks",
        json={
            "title": "Send invoice",
            "customer_id": cust["id"],
            "due_date": due,
            "priority": "high",
        },
    )
    assert task.status_code == 201

    # Other executive sees 0 tasks
    client.post("/auth/logout")
    login_as(other_executive_user.email, "ExecPass@123!")
    other_tasks = client.get("/api/v1/tasks").get_json()["data"]
    assert len(other_tasks) == 0

    # Manager sees executive_user's task
    client.post("/auth/logout")
    login_as(manager_user.email, "ManagerPass@123!")
    mgr_tasks = client.get("/api/v1/tasks").get_json()["data"]
    assert len(mgr_tasks) == 1
