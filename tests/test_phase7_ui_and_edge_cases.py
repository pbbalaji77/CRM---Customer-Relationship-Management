"""Phase 7 tests: full UI routes, API edge cases, and coverage completeness."""

import io
from datetime import datetime, timedelta, timezone

from app.services.auth_service import generate_password_reset_token


def test_web_auth_profile_and_users_ui(client, admin_user, executive_user, login_as):
    """Exercise web login, profile updates, password reset forms, and admin user UI."""
    # Unauthenticated root redirects to login
    root = client.get("/", follow_redirects=False)
    assert root.status_code == 302
    assert "/auth/login" in root.location

    # Forgot password form
    assert client.get("/auth/forgot-password").status_code == 200
    fp = client.post(
        "/auth/forgot-password",
        data={"email": executive_user.email},
        follow_redirects=True,
    )
    assert fp.status_code == 200

    # Reset password form
    with client.application.app_context():
        token = generate_password_reset_token(executive_user)
    assert client.get(f"/auth/reset-password/{token}").status_code == 200
    rp = client.post(
        f"/auth/reset-password/{token}",
        data={"new_password": "WebReset@123!", "confirm_password": "WebReset@123!"},
        follow_redirects=True,
    )
    assert rp.status_code == 200

    # Web login + profile update + password change
    login_resp = client.post(
        "/auth/login",
        data={"email": executive_user.email, "password": "WebReset@123!"},
        follow_redirects=True,
    )
    assert login_resp.status_code == 200

    prof = client.post(
        "/profile",
        data={"action": "profile", "name": "Exec Renamed"},
        follow_redirects=True,
    )
    assert b"Exec Renamed" in prof.data

    chpass = client.post(
        "/profile",
        data={
            "action": "password",
            "current_password": "WebReset@123!",
            "new_password": "ExecPassNew@123!",
            "confirm_password": "ExecPassNew@123!",
        },
        follow_redirects=True,
    )
    assert chpass.status_code == 200
    client.post("/auth/logout")

    # Admin user UI create + toggle + API update
    login_as(admin_user.email, "AdminPass@123!")
    create_ui = client.post(
        "/users/create",
        data={
            "name": "UI Rep",
            "email": "uirep@test.local",
            "password": "UiRepPass@123!",
            "role": "executive",
        },
        follow_redirects=True,
    )
    assert b"UI Rep" in create_ui.data

    users_list = client.get("/api/v1/users").get_json()["data"]
    ui_rep = next(u for u in users_list if u["email"] == "uirep@test.local")

    toggle = client.post(
        f"/users/{ui_rep['id']}/toggle",
        data={"action": "toggle"},
        follow_redirects=True,
    )
    assert toggle.status_code == 200

    patch_user = client.patch(
        f"/api/v1/users/{ui_rep['id']}",
        json={"name": "UI Rep Updated", "is_active": True, "unlock": True},
    )
    assert patch_user.status_code == 200
    assert patch_user.get_json()["data"]["name"] == "UI Rep Updated"


def test_web_crm_pages_and_crud_forms(client, executive_user, login_as):
    """Exercise Customer, Lead, Deal, Activity, Task, and Notification web UI flows."""
    login_as(executive_user.email, "ExecPass@123!")

    # Customers UI: list, new, detail, edit, export, import, delete
    assert client.get("/customers").status_code == 200
    assert client.get("/customers/new").status_code == 200

    created = client.post(
        "/customers/new",
        data={
            "name": "Web Buyer",
            "email": "webbuyer@test.local",
            "phone": "+1-555-777-1111",
            "company": "WebCo",
            "city": "Austin",
        },
        follow_redirects=True,
    )
    assert b"Web Buyer" in created.data

    cust_id = client.get("/api/v1/customers").get_json()["data"][0]["id"]
    assert client.get(f"/customers/{cust_id}/edit").status_code == 200
    edited = client.post(
        f"/customers/{cust_id}/edit",
        data={"name": "Web Buyer Edited", "email": "webbuyer@test.local", "city": "Denver"},
        follow_redirects=True,
    )
    assert b"Web Buyer Edited" in edited.data

    assert client.get("/customers/export").status_code == 200
    csv_bytes = b"name,email\nImported Web,imported@web.test\n"
    imp = client.post(
        "/customers/import",
        data={"file": (io.BytesIO(csv_bytes), "web.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert imp.status_code == 200

    # Leads UI + API update/delete
    assert (
        client.post(
            "/leads/create",
            data={"title": "Web Lead", "customer_id": cust_id, "estimated_value": "4500"},
            follow_redirects=True,
        ).status_code
        == 200
    )
    leads = client.get("/api/v1/leads").get_json()["data"]
    assert len(leads) >= 1
    lid = leads[0]["id"]
    assert client.get(f"/api/v1/leads/{lid}").status_code == 200
    assert client.patch(f"/api/v1/leads/{lid}", json={"notes": "Updated note"}).status_code == 200

    # Deals UI + API update/delete
    assert client.get("/deals").status_code == 200
    assert (
        client.post(
            "/deals/create",
            data={
                "title": "Web Deal",
                "customer_id": cust_id,
                "value": "19000",
                "probability": "70",
            },
            follow_redirects=True,
        ).status_code
        == 200
    )
    deals = client.get("/api/v1/deals").get_json()["data"]
    did = deals[0]["id"]
    assert client.get(f"/api/v1/deals/{did}").status_code == 200
    assert (
        client.post(
            f"/deals/{did}/status", data={"status": "Won"}, follow_redirects=True
        ).status_code
        == 200
    )

    # Activities UI + API list
    assert client.get("/activities").status_code == 200
    assert (
        client.post(
            "/activities/create",
            data={"customer_id": cust_id, "activity_type": "email", "subject": "Sent deck"},
            follow_redirects=True,
        ).status_code
        == 200
    )
    assert len(client.get("/api/v1/activities").get_json()["data"]) >= 1

    # Tasks UI + API update/delete
    assert client.get("/tasks").status_code == 200
    due_str = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
    assert (
        client.post(
            "/tasks/create",
            data={
                "title": "Web Task",
                "due_date": due_str,
                "priority": "high",
                "customer_id": cust_id,
            },
            follow_redirects=True,
        ).status_code
        == 200
    )
    tasks = client.get("/api/v1/tasks").get_json()["data"]
    tid = tasks[0]["id"]
    assert client.patch(f"/api/v1/tasks/{tid}", json={"priority": "urgent"}).status_code == 200
    assert (
        client.post(
            f"/tasks/{tid}/status", data={"status": "completed"}, follow_redirects=True
        ).status_code
        == 200
    )

    # Notifications UI + mark-all-read
    assert client.get("/notifications").status_code == 200
    assert client.post("/notifications/read-all", follow_redirects=True).status_code == 200
    assert client.post("/api/v1/notifications/read-all").status_code == 200

    # Cleanup API deletes & UI delete
    assert client.delete(f"/api/v1/tasks/{tid}").status_code == 200
    assert client.delete(f"/api/v1/deals/{did}").status_code == 200
    assert client.delete(f"/api/v1/leads/{lid}").status_code == 200
    assert client.post(f"/customers/{cust_id}/delete", follow_redirects=True).status_code == 200


def test_theme_modes_default_light_dark_present(client, executive_user, login_as):
    """Verify Default, Light, and Dark theme controls and external theme.js asset."""
    login_page = client.get("/auth/login")
    assert login_page.status_code == 200
    assert b'data-theme-choice="default"' in login_page.data
    assert b'data-theme-choice="light"' in login_page.data
    assert b'data-theme-choice="dark"' in login_page.data
    assert b"/static/js/theme.js" in login_page.data

    theme_js = client.get("/static/js/theme.js")
    assert theme_js.status_code == 200
    assert b"crm_theme" in theme_js.data

    login_as(executive_user.email, "ExecPass@123!")
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b'data-theme-choice="default"' in dash.data
    assert b'data-theme-choice="light"' in dash.data
    assert b'data-theme-choice="dark"' in dash.data


def test_vercel_static_site_bundle_exists():
    """Verify zero-server static bundle for GitHub/Vercel deployment."""
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    vercel_path = root / "vercel.json"
    if vercel_path.exists():
        vercel_cfg = json.loads(vercel_path.read_text(encoding="utf-8"))
        assert vercel_cfg["outputDirectory"] == "public"

    index_html = (root / "public" / "index.html").read_text(encoding="utf-8")
    assert 'src="./js/theme.js"' in index_html
    assert 'src="./js/app.js"' in index_html
    assert (root / "public" / "css" / "main.css").is_file()
    assert (root / "public" / "js" / "theme.js").is_file()
    assert (root / "public" / "js" / "app.js").is_file()
    assert "[hidden]" in (root / "public" / "css" / "main.css").read_text(encoding="utf-8")
    assert "[hidden]" in (root / "app" / "static" / "css" / "main.css").read_text(encoding="utf-8")
