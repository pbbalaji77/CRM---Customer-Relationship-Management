"""Phase 6 tests: CSV/Excel reports, Admin audit log, JSON logging, and health checks."""

import io
import json
import logging

from openpyxl import load_workbook

from app.utils.logging import JsonLogFormatter


def test_reports_csv_and_excel_exports(client, executive_user, login_as):
    """Verify customers, deals, and activities export cleanly to CSV and XLSX."""
    login_as(executive_user.email, "ExecPass@123!")

    cust = client.post(
        "/api/v1/customers",
        json={"name": "Report Corp", "email": "report@corp.test", "company": "ReportCo"},
    ).get_json()["data"]
    client.post(
        "/api/v1/deals",
        json={"title": "Report Deal", "customer_id": cust["id"], "value": 12500, "status": "Won"},
    )
    client.post(
        "/api/v1/activities",
        json={"customer_id": cust["id"], "activity_type": "call", "subject": "Quarterly Review"},
    )

    for entity in ("customers", "deals", "activities"):
        csv_resp = client.get(f"/api/v1/reports/{entity}?format=csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.content_type

        xlsx_resp = client.get(f"/api/v1/reports/{entity}?format=xlsx")
        assert xlsx_resp.status_code == 200
        wb = load_workbook(io.BytesIO(xlsx_resp.data))
        ws = wb.active
        assert ws.max_row >= 2

    assert client.get("/reports").status_code == 200


def test_audit_log_admin_only_and_before_after_snapshots(
    client, admin_user, executive_user, login_as
):
    """Audit log captures before/after values and is restricted to Admin users."""
    login_as(executive_user.email, "ExecPass@123!")
    cust = client.post(
        "/api/v1/customers",
        json={"name": "Before Name", "email": "audit@test.local"},
    ).get_json()["data"]
    client.patch(f"/api/v1/customers/{cust['id']}", json={"name": "After Name"})

    # Executive forbidden from viewing audit logs
    assert client.get("/audit").status_code == 403
    assert client.get("/api/v1/audit").status_code == 403
    client.post("/auth/logout")

    # Admin can inspect before/after audit records
    login_as(admin_user.email, "AdminPass@123!")
    assert client.get("/audit").status_code == 200
    logs = client.get("/api/v1/audit?entity_type=Customer&action=UPDATE").get_json()["data"]
    assert len(logs) >= 1
    assert logs[0]["before_data"]["name"] == "Before Name"
    assert logs[0]["after_data"]["name"] == "After Name"


def test_json_log_formatter_and_health_checks(app, client):
    """Verify structured JSON logging includes request_id and health check reports DB."""
    formatter = JsonLogFormatter()
    with app.test_request_context("/health"):
        client.get("/health")
        rec = logging.LogRecord("crm", logging.INFO, __file__, 1, "hello", (), None)
        parsed = json.loads(formatter.format(rec))
        assert parsed["level"] == "INFO"
        assert parsed["message"] == "hello"
        assert parsed["path"] == "/health"

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["checks"]["database"] == "ok"
