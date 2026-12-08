"""Shared pytest fixtures — uses in-memory SQLite via TestConfig.

The filename must be exactly conftest.py: pytest auto-loads it
(conftest = configuration for tests). Rename it and fixtures won't inject.
"""
import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db

# A fixture is prepared test setup that pytest builds and hands to your test.
@pytest.fixture
def app():
    """Fresh Flask app + empty in-memory DB for each test.

    @pytest.fixture = pytest injects this when a test (or another fixture)
    has a parameter named "app". yield → test runs → then teardown below.
    """
    # Fresh empty tables per test (create_all inside create_app).
    application = create_app(TestConfig)
    yield application  # test runs here; code below is teardown
    with application.app_context():
        db.session.remove()   # clear session
        db.drop_all()         # drop tables so the next test starts empty
        db.engine.dispose()   # close SQLite connections (avoids ResourceWarning)


@pytest.fixture
def client(app):
    """Fake HTTP client (no real server). Depends on app fixture by name.

    app.test_client() is a Flask built-in — in-process requests to our routes
    (no make run / no port). pytest only injects this; Flask creates the client.
    """
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    """Logged-in user headers for expense tests (`Authorization: Bearer …`)."""
    return register_and_login(client)


def register_and_login(client, *, email="asha@example.com", password="Str0ngPass!99x"):
    """Helper (not a fixture): register → login → Authorization headers."""
    client.post("/auth/register", json={"email": email, "password": password})
    res = client.post("/auth/login", json={"email": email, "password": password})
    token = res.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


