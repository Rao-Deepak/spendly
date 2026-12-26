import os
import re
import secrets
import sqlite3
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import (
    create_user,
    get_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

load_dotenv(Path(__file__).resolve().parent / ".env")

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
# Lower this only for local testing, through .env.
MIN_PASSWORD_LENGTH = int(os.environ.get("MIN_PASSWORD_LENGTH") or 8)

app = Flask(__name__)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    app.secret_key = secrets.token_hex(32)
    app.logger.warning(
        "SECRET_KEY is not set; using a temporary key, so logins will not "
        "survive a restart. See .env.example."
    )

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Authentication helpers                                              #
# ------------------------------------------------------------------ #

@app.before_request
def load_current_user():
    """Set g.user to the logged-in user's row, or None."""
    g.user = None
    if request.endpoint != "static" and "user_id" in session:
        g.user = get_user_by_id(session["user_id"])
        if g.user is None:
            session.clear()


def login_required(view):
    """Redirect to the login page unless a user is logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def log_in(user_id):
    """Start a fresh session for a user."""
    session.clear()
    session["user_id"] = user_id


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html", min_length=MIN_PASSWORD_LENGTH)

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    def fail(error, status, link_url=None, link_text=None):
        page = render_template(
            "register.html",
            error=error,
            link_url=link_url,
            link_text=link_text,
            name=name,
            email=email,
            min_length=MIN_PASSWORD_LENGTH,
        )
        return page, status

    if not (name and email and password and confirm_password):
        return fail("All fields are required.", 400)
    if g.user and email == g.user["email"]:
        return fail(
            "You are already registered.",
            409,
            url_for("dashboard"),
            "Please go to your dashboard.",
        )
    if not EMAIL_PATTERN.fullmatch(email):
        return fail("Please enter a valid email address.", 400)
    if len(password) < MIN_PASSWORD_LENGTH:
        return fail(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters.", 400
        )
    if password != confirm_password:
        return fail("Passwords do not match.", 400)

    # The UNIQUE constraint is the duplicate check, so simultaneous sign-ups
    # with the same email can't both get through.
    try:
        user_id = create_user(name, email, password)
    except sqlite3.IntegrityError:
        return fail(
            "This email is already registered.",
            409,
            url_for("login"),
            "Please log in.",
        )

    log_in(user_id)
    return redirect(url_for("dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if g.user:
            return redirect(url_for("dashboard"))
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not (email and password):
        error = "Email and password are required."
        return render_template("login.html", error=error, email=email), 400

    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        error = "Invalid email or password."
        return render_template("login.html", error=error, email=email), 401

    log_in(user["id"])
    return redirect(url_for("dashboard"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    expenses = get_expenses(g.user["id"])
    total = sum(expense["amount"] for expense in expenses)
    return render_template("dashboard.html", expenses=expenses, total=total)


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/profile")
@login_required
def profile():
    return "Profile page — coming in Step 4"


@app.route("/expenses/add")
@login_required
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
@login_required
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
@login_required
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
