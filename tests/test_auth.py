import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from werkzeug.security import check_password_hash

from conftest import PASSWORD, Browser
from database import db

PRIVATE_PAGES = ["/dashboard", "/profile", "/expenses", "/expenses/add",
                 "/expenses/1/edit", "/expenses/1/delete"]


def count(table):
    with closing(db.get_db()) as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_register_saves_a_hashed_password_and_signs_in(browser):
    response = browser.post("/register", name="  O'Brien <b> ", email=" New@Example.COM ",
                            password=PASSWORD, confirm_password=PASSWORD)
    assert response.location == "/dashboard"
    user = db.get_user_by_email("new@example.com")
    assert user["name"] == "O'Brien <b>"
    assert user["created_at"]
    assert user["password_hash"] != PASSWORD
    assert check_password_hash(user["password_hash"], PASSWORD)
    page = browser.get("/dashboard").text
    assert "Your account is ready" in page
    assert "O&#39;Brien &lt;b&gt;" in page


@pytest.mark.parametrize("change, message", [
    ({"name": ""}, "All fields are required."),
    ({"name": "   "}, "All fields are required."),
    ({"email": ""}, "All fields are required."),
    ({"password": ""}, "All fields are required."),
    ({"confirm_password": ""}, "All fields are required."),
    ({"name": "x" * 101}, "Name can&#39;t be longer than 100 characters."),
    ({"email": "notanemail"}, "Please enter a valid email address."),
    ({"email": "a@b"}, "Please enter a valid email address."),
    ({"password": "short", "confirm_password": "short"}, "at least 8 characters"),
    ({"confirm_password": PASSWORD + " "}, "Passwords do not match."),
])
def test_register_rejects_bad_input(browser, change, message):
    form = dict(name="Asha", email="a@example.com", password=PASSWORD, confirm_password=PASSWORD)
    response = browser.post("/register", **{**form, **change})
    assert response.status_code == 400
    assert message in response.text
    assert PASSWORD not in response.text
    assert count("users") == 0


def test_duplicate_email_is_rejected_whatever_its_case(user):
    response = Browser().register("ASHA@Example.com")
    assert response.status_code == 409
    assert "This email is already registered." in response.text
    assert '<a href="/login">Please log in.</a>' in response.text
    response = user.register("asha@example.com")
    assert response.status_code == 409
    assert "You are already registered." in response.text
    assert count("users") == 1


def test_login_and_logout(user):
    response = user.post("/logout")
    assert response.location == "/login"
    assert "You have been signed out." in user.get("/login").text
    for url in PRIVATE_PAGES:
        assert user.get(url).location == f"/login?next={url}"
    response = user.login("asha@example.com", "wrong password")
    assert response.status_code == 401
    assert "Invalid email or password." in response.text
    assert user.login("ASHA@example.com").location == "/dashboard"
    assert user.get("/dashboard").status_code == 200
    assert user.get("/login").location == "/dashboard"


def test_signing_in_returns_to_the_wanted_page(user):
    user.post("/logout")
    url = "/expenses?period=last-month&category=Food"
    login = user.get(url).location
    page = user.get(login).text
    assert f'name="next" value="{url.replace("&", "&amp;")}"' in page
    # A failed attempt keeps it, and so does switching to the register page.
    page = user.post("/login", email="asha@example.com", password="no", next=url).text
    assert 'name="next"' in page and 'href="/register?next=/expenses' in page
    response = user.post("/login", email="asha@example.com", password=PASSWORD, next=url)
    assert response.location == url
    assert user.get(login).location == url  # already signed in

    response = Browser().post("/register", name="New", email="new@example.com",
                              password=PASSWORD, confirm_password=PASSWORD, next="/insights")
    assert response.location == "/insights"


@pytest.mark.parametrize("target", [
    "https://evil.com", "//evil.com", "/\\evil.com", "/\t/evil.com", "/\n//evil.com",
    "javascript:alert(1)", "evil.com", "/ok\r\nX: y", "",
])
def test_signing_in_never_leaves_the_site(user, target):
    user.post("/logout")
    assert 'name="next"' not in user.client.get("/login", query_string={"next": target}).text
    response = user.post("/login", email="asha@example.com", password=PASSWORD, next=target)
    assert response.location == "/dashboard"


def test_private_pages_are_not_cached(user):
    assert user.get("/dashboard").headers["Cache-Control"] == "no-store"


def test_logout_needs_post(user):
    response = user.get("/logout")
    assert response.status_code == 405
    assert "POST" in response.headers["Allow"]
    assert user.get("/dashboard").status_code == 200


@pytest.mark.parametrize("url", [
    "/login", "/register", "/logout", "/expenses/add", "/expenses/1/delete",
    "/profile/name", "/profile/password", "/profile/budget",
])
def test_posts_need_this_sessions_csrf_token(user, url):
    other_token = Browser().token()
    for data in ({}, {"csrf_token": "wrong"}, {"csrf_token": "é"}, {"csrf_token": other_token}):
        response = user.client.post(url, data=data)
        assert response.status_code == 400
        assert "Your session has expired" in response.text
    assert user.get("/dashboard").status_code == 200


def test_login_is_blocked_after_five_failures(user, other_user):
    guest = Browser()
    for email in ("asha@example.com", "nobody@example.com"):
        for _ in range(5):
            assert guest.login(email, "wrong password").status_code == 401
        response = guest.login(email)
        assert response.status_code == 429
        assert "Too many failed attempts" in response.text
    assert guest.login("ravi@example.com").location == "/dashboard"

    # Being blocked adds no failures, so the block ends 15 minutes after them.
    assert count("login_attempts") == 10
    with closing(db.get_db()) as conn, conn:
        conn.execute("UPDATE login_attempts SET attempted_at = datetime('now', '-16 minutes')")
    assert Browser().login("asha@example.com").location == "/dashboard"


def test_successful_login_resets_the_failure_count(user):
    guest = Browser()
    for _ in range(2):
        for _ in range(4):
            assert guest.login("asha@example.com", "wrong password").status_code == 401
        assert guest.login("asha@example.com").location == "/dashboard"
        guest.post("/logout")


def test_changing_password_ends_other_sessions(user):
    laptop = Browser()
    laptop.login("asha@example.com")
    new = "another password"

    def change(**data):
        form = dict(current_password=PASSWORD, password=new, confirm_password=new)
        return user.post("/profile/password", **{**form, **data})

    assert "Your current password is incorrect." in change(current_password="nope").text
    assert "at least 8 characters" in change(password="short").text
    assert "Passwords do not match." in change(confirm_password="different").text
    assert laptop.get("/dashboard").status_code == 200

    assert change().location == "/profile"
    assert user.get("/dashboard").status_code == 200
    assert laptop.get("/dashboard").location == "/login?next=/dashboard"
    assert Browser().login("asha@example.com").status_code == 401
    assert Browser().login("asha@example.com", new).location == "/dashboard"


def test_profile_shows_and_updates_the_name(user):
    page = user.get("/profile").text
    assert "asha@example.com" in page and "Asha Rao" in page
    assert user.post("/profile/name", name=" Asha R. ").location == "/profile"
    assert db.get_user_by_id(user.user_id)["name"] == "Asha R."
    assert user.post("/profile/name", name=" ").status_code == 400
    assert user.post("/profile/name", name="x" * 101).status_code == 400
    assert db.get_user_by_id(user.user_id)["name"] == "Asha R."


@pytest.mark.parametrize("url", ["/", "/login", "/register", "/terms", "/privacy"])
def test_public_pages(browser, user, url):
    response = Browser().get(url)
    assert response.status_code == 200
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'self'" in response.headers["Content-Security-Policy"]
    if url != "/login":
        assert user.get(url).status_code == 200


def test_unknown_pages_are_styled_404s(browser):
    for response in (browser.get("/nope"), browser.client.post("/nope")):
        assert response.status_code == 404
        assert "find that page" in response.text and "navbar" in response.text


def test_oversized_form_is_rejected(browser):
    assert browser.post("/register", name="x" * 100_000).status_code == 413


def test_theme_cookie(browser):
    assert "data-theme" not in browser.get("/").text
    browser.client.set_cookie("theme", "dark")
    assert '<html lang="en" data-theme="dark">' in browser.get("/").text
    browser.register("asha@example.com")
    browser.post("/logout")
    assert 'data-theme="dark"' in browser.get("/login").text
    browser.client.set_cookie("theme", '"><script>')
    assert "data-theme" not in browser.get("/").text


def test_production_settings(tmp_path):
    """APP_ENV=production needs a key, and is stricter about everything else."""
    script = (
        "import sys, pathlib; from database import db; "
        "db.DB_PATH = pathlib.Path(sys.argv[1]); import app; "
        "print(app.MIN_PASSWORD_LENGTH, app.app.config['SESSION_COOKIE_SECURE'], "
        "db.get_user_by_email('demo@spendly.com'))"
    )

    def run(key):
        env = {**os.environ, "APP_ENV": "production", "SECRET_KEY": key,
               "MIN_PASSWORD_LENGTH": "4"}
        return subprocess.run([sys.executable, "-c", script, str(tmp_path / "prod.db")],
                              cwd=Path(__file__).parent.parent, env=env,
                              capture_output=True, text=True)

    assert run("a-real-key").stdout.split() == ["8", "True", "None"]
    assert "SECRET_KEY must be set in production" in run("").stderr
