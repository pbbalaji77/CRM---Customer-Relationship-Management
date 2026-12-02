"""Pytest fixtures for unit and integration tests."""

import pytest

from app import create_app
from app.extensions import db as _db
from app.models import User


@pytest.fixture()
def app():
    """Create application configured for isolated testing."""
    application = create_app("testing")
    with application.app_context():
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def db(app):
    """Provide the SQLAlchemy database instance."""
    return _db


@pytest.fixture()
def client(app):
    """Provide a Flask test client."""
    return app.test_client()


@pytest.fixture()
def admin_user(db) -> User:
    """Create and persist an Admin test user."""
    user = User(name="Admin User", email="admin@test.local", role="admin", is_active=True)
    user.set_password("AdminPass@123!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def manager_user(db) -> User:
    """Create and persist a Manager test user."""
    user = User(
        name="Manager User", email="manager@test.local", role="manager", is_active=True
    )
    user.set_password("ManagerPass@123!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def executive_user(db, manager_user) -> User:
    """Create and persist an Executive test user reporting to manager_user."""
    user = User(
        name="Exec One",
        email="exec1@test.local",
        role="executive",
        manager_id=manager_user.id,
        is_active=True,
    )
    user.set_password("ExecPass@123!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def other_executive_user(db) -> User:
    """Create and persist an independent Executive user on another team."""
    user = User(
        name="Exec Two",
        email="exec2@test.local",
        role="executive",
        is_active=True,
    )
    user.set_password("ExecPass@123!")
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def login_as(client):
    """Helper fixture to authenticate a test client as any user."""

    def _login(email: str, password: str):
        return client.post(
            "/auth/login",
            data={"email": email, "password": password},
            follow_redirects=False,
        )

    return _login
