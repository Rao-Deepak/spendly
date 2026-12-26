"""Tests run against a temporary database, never expense_tracker.db."""
import os
import re
import tempfile
from contextlib import closing
from pathlib import Path

import pytest

# These must be set before app.py is imported, because importing it creates the
# tables. Real environment variables win over .env, so .env can't change them.
os.environ.update(
    SECRET_KEY="test-key", MIN_PASSWORD_LENGTH="8", APP_ENV="testing", CONTACT_EMAIL=""
)

from database import db  # noqa: E402

REAL_DB = db.DB_PATH
_temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
db.DB_PATH = Path(_temp_dir.name) / "test.db"

import app as app_module  # noqa: E402

PASSWORD = "correct horse"


class Browser:
    """A test client that fills in the CSRF token like a real form would."""

    def __init__(self):
        self.client = app_module.app.test_client()

    def get(self, url):
        return self.client.get(url)

    def token(self):
        page = self.get("/register").text  # a form page open to everyone
        return re.search(r'name="csrf_token" value="([^"]+)"', page)[1]

    def post(self, url, **data):
        return self.client.post(url, data={"csrf_token": self.token(), **data})

    def register(self, email, name="Asha Rao", password=PASSWORD):
        return self.post("/register", name=name, email=email,
                         password=password, confirm_password=password)

    def login(self, email, password=PASSWORD):
        return self.post("/login", email=email, password=password)


@pytest.fixture
def app():
    """Give every test an empty database."""
    assert db.DB_PATH != REAL_DB
    with closing(db.get_db()) as conn, conn:
        for table in ("expenses", "budgets", "login_attempts", "users"):
            conn.execute(f"DELETE FROM {table}")
    app_module.app.config["TESTING"] = True
    return app_module.app


@pytest.fixture
def browser(app):
    return Browser()


@pytest.fixture
def user(browser):
    """A browser that is signed in, with the user's id as .user_id."""
    assert browser.register("asha@example.com").location == "/dashboard"
    browser.user_id = db.get_user_by_email("asha@example.com")["id"]
    return browser


@pytest.fixture
def other_user(app):
    other = Browser()
    other.register("ravi@example.com", name="Ravi Nair")
    other.user_id = db.get_user_by_email("ravi@example.com")["id"]
    return other


@pytest.fixture
def fixed_today(monkeypatch):
    """Pretend today is Thursday, 14 May 2026."""
    from datetime import date
    monkeypatch.setattr(app_module, "today", lambda: date(2026, 5, 14))
