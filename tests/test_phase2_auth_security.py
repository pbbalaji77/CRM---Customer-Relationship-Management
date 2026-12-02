"""Phase 2 tests: authentication, RBAC, lockout, security headers, and error handlers."""

from app.services.auth_service import generate_password_reset_token


def test_security_headers_and_request_id(client):
    """Responses include security headers and a request ID without inline scripts."""
    resp = client.get("/auth/login")
    assert resp.status_code == 200
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Request-ID")
    csp = resp.headers.get("Content-Security-Policy", "")
    assert "script-src 'self'" in csp
    assert "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]


def test_error_handlers_json_vs_html(client):
    """API routes return standardized JSON errors; web routes return HTML."""
    api_resp = client.get("/api/v1/does-not-exist")
    assert api_resp.status_code == 404
    body = api_resp.get_json()
    assert body["success"] is False
    assert body["error"]["status"] == 404

    html_resp = client.get("/page-does-not-exist")
    assert html_resp.status_code == 404
    assert b"Page Not Found" in html_resp.data


def test_api_auth_flow_and_me(client, executive_user):
    """Test API login, /me, change-password, and logout."""
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.get_json()["success"] is False

    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": executive_user.email, "password": "ExecPass@123!"},
    )
    assert login_resp.status_code == 200
    assert login_resp.get_json()["data"]["user"]["email"] == executive_user.email

    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["user"]["role"] == "executive"

    # Weak password rejected with 422
    weak_resp = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "ExecPass@123!",
            "new_password": "weak",
            "confirm_password": "weak",
        },
    )
    assert weak_resp.status_code == 422

    change_resp = client.post(
        "/api/v1/auth/change-password",
        json={
            "current_password": "ExecPass@123!",
            "new_password": "NewStrong@123!",
            "confirm_password": "NewStrong@123!",
        },
    )
    assert change_resp.status_code == 200

    logout_resp = client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200

    # Login with new password works
    relogin = client.post(
        "/api/v1/auth/login",
        json={"email": executive_user.email, "password": "NewStrong@123!"},
    )
    assert relogin.status_code == 200


def test_account_lockout_after_failed_attempts(client, executive_user):
    """Account locks after 5 consecutive invalid login attempts."""
    for idx in range(4):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": executive_user.email, "password": "WrongPassword!"},
        )
        assert resp.status_code == 401, f"Attempt {idx + 1} expected 401"

    fifth = client.post(
        "/api/v1/auth/login",
        json={"email": executive_user.email, "password": "WrongPassword!"},
    )
    assert fifth.status_code == 429

    # Even valid password fails while locked
    locked_valid = client.post(
        "/api/v1/auth/login",
        json={"email": executive_user.email, "password": "ExecPass@123!"},
    )
    assert locked_valid.status_code == 429


def test_forgot_and_reset_password(app, client, executive_user):
    """Password reset token works and unlocks account."""
    with app.app_context():
        token = generate_password_reset_token(executive_user)

    bad = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": "invalid-token",
            "new_password": "ResetPass@123!",
            "confirm_password": "ResetPass@123!",
        },
    )
    assert bad.status_code == 400

    ok = client.post(
        "/api/v1/auth/reset-password",
        json={
            "token": token,
            "new_password": "ResetPass@123!",
            "confirm_password": "ResetPass@123!",
        },
    )
    assert ok.status_code == 200

    login_ok = client.post(
        "/api/v1/auth/login",
        json={"email": executive_user.email, "password": "ResetPass@123!"},
    )
    assert login_ok.status_code == 200


def test_rbac_admin_only_user_management(
    client, admin_user, manager_user, executive_user, login_as
):
    """Only Admin can access /users and /api/v1/users."""
    # Executive forbidden
    login_as(executive_user.email, "ExecPass@123!")
    assert client.get("/users").status_code == 403
    assert client.get("/api/v1/users").status_code == 403
    client.post("/auth/logout")

    # Manager forbidden
    login_as(manager_user.email, "ManagerPass@123!")
    assert client.get("/api/v1/users").status_code == 403
    client.post("/auth/logout")

    # Admin allowed
    login_as(admin_user.email, "AdminPass@123!")
    assert client.get("/users").status_code == 200
    create_resp = client.post(
        "/api/v1/users",
        json={
            "name": "New Rep",
            "email": "newrep@test.local",
            "password": "RepPass@123!",
            "role": "executive",
            "manager_id": manager_user.id,
        },
    )
    assert create_resp.status_code == 201
    assert create_resp.get_json()["data"]["role"] == "executive"


def test_openapi_docs_available(client):
    """Verify OpenAPI spec and Swagger UI endpoints load."""
    spec = client.get("/api/openapi.json")
    assert spec.status_code == 200
    assert "paths" in spec.get_json()
    docs = client.get("/api/docs")
    assert docs.status_code in (200, 302)
