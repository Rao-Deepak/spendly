import hashlib
import hmac
import math
import os
import re
import secrets
import sqlite3
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash

from database import db
from periods import (
    FILTER_PERIODS,
    PERIODS,
    add_months,
    axis_ticks,
    bucket_totals,
    locate,
    parse_date,
    period_range,
    previous_to_date,
    today,
)
from samples import sample_expenses

load_dotenv(Path(__file__).resolve().parent / ".env")

PRODUCTION = os.environ.get("APP_ENV") == "production"

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MAX_NAME_LENGTH = 100
MAX_EMAIL_LENGTH = 254
MAX_TITLE_LENGTH = 100
MAX_DESCRIPTION_LENGTH = 200
MAX_AMOUNT = Decimal("99999999.99")
MAX_LOGIN_FAILURES = 5
LOGIN_WINDOW_MINUTES = 15
EXPENSES_PER_PAGE = 20
THEMES = ("light", "dark")
# A path on this site: one leading slash, and none of the characters that
# browsers drop or turn into a slash ("//evil.com", "/\\evil.com").
LOCAL_PATH = re.compile(r"/(?![/\\])[!-\[\]-~]*")

# Lower this only for local testing, through .env. Production ignores less than 8.
MIN_PASSWORD_LENGTH = int(os.environ.get("MIN_PASSWORD_LENGTH") or 8)
if PRODUCTION:
    MIN_PASSWORD_LENGTH = max(MIN_PASSWORD_LENGTH, 8)

app = Flask(__name__)
app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=PRODUCTION,  # needs HTTPS, so not in development
    MAX_CONTENT_LENGTH=64 * 1024,
    CONTACT_EMAIL=os.environ.get("CONTACT_EMAIL"),
)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    if PRODUCTION:
        raise RuntimeError("SECRET_KEY must be set in production. See .env.example.")
    app.secret_key = secrets.token_hex(32)
    app.logger.warning(
        "SECRET_KEY is not set; using a temporary key, so logins will not "
        "survive a restart. See .env.example."
    )

db.init_db()
if not PRODUCTION:
    db.seed_db()  # the demo account's password is public


# ------------------------------------------------------------------ #
# Template helpers                                                    #
# ------------------------------------------------------------------ #

@app.template_filter()
def inr(amount):
    """Format an amount with Indian digit grouping: 1234567.5 -> ₹12,34,567.50"""
    whole, paise = f"{abs(amount):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    if head:
        tail = re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", head) + "," + tail
    return f"{'-' if amount < 0 else ''}₹{tail}.{paise}"


@app.template_filter()
def inr_short(amount):
    """Format a chart axis value: 1500 -> ₹1,500, 20000 -> ₹20K, 150000 -> ₹1.5L"""
    for size, suffix in ((10_000_000, "Cr"), (100_000, "L"), (1_000, "K")):
        if amount >= size and amount >= 10_000:
            return f"₹{amount / size:g}{suffix}"
    return f"₹{amount:,.0f}"


@app.template_filter()
def nice_date(value):
    """Format a date or an ISO date or timestamp: 2026-12-05 -> 5 Dec 2026"""
    if isinstance(value, str):
        value = date.fromisoformat(value[:10])
    return f"{value.day} {value:%b %Y}"


@app.template_global()
def csrf_token():
    """Return the session's CSRF token. Every POST form must include it."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


@app.context_processor
def inject_theme():
    """Give templates the saved theme, or None to follow the device's setting."""
    theme = request.cookies.get("theme")
    return {"theme": theme if theme in THEMES else None}


# ------------------------------------------------------------------ #
# Authentication and security helpers                                 #
# ------------------------------------------------------------------ #

def password_fingerprint(user):
    """Identify the user's current password, so changing it ends old sessions."""
    return hmac.new(
        app.secret_key.encode(), user["password_hash"].encode(), hashlib.sha256
    ).hexdigest()


@app.before_request
def load_current_user():
    """Set g.user to the logged-in user's row, or None."""
    g.user = None
    if request.endpoint == "static" or "user_id" not in session:
        return
    user = db.get_user_by_id(session["user_id"])
    if user and hmac.compare_digest(
        session.get("password_fingerprint", ""), password_fingerprint(user)
    ):
        g.user = user
    else:
        session.clear()


@app.before_request
def check_csrf_token():
    """Reject any POST without this session's token."""
    # With no endpoint, Flask is about to answer 404 or 405 anyway.
    if request.method != "POST" or request.endpoint is None:
        return
    expected = session.get("csrf_token", "")
    sent = request.form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected.encode(), sent.encode()):
        abort(
            400,
            "Your session has expired. Please go back, reload the page and try again.",
        )


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; "
        "frame-src https://www.youtube.com https://www.youtube-nocookie.com; "
        "object-src 'none'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'self'"
    )
    if g.get("user"):
        # Keep private pages out of the Back button's reach after logout.
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(HTTPException)
def show_error(error):
    """Show a styled page for every HTTP error, including unexpected 500s."""
    response = error.get_response()
    response.data = render_template("error.html", error=error)
    response.content_type = "text/html; charset=utf-8"
    return response


def next_path():
    """Return the page to open after signing in, or None.

    Only paths on this site count, so a link can't send people elsewhere.
    """
    path = request.values.get("next", "")
    return path if LOCAL_PATH.fullmatch(path) else None


def login_required(view):
    """Redirect to the login page, and back afterwards, unless logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            # A POST can't be repeated by a redirect, so only pages are remembered.
            wanted = request.full_path.rstrip("?") if request.method == "GET" else None
            return redirect(url_for("login", next=wanted))
        return view(*args, **kwargs)

    return wrapped


def log_in(user_id):
    """Start a fresh session for a user."""
    user = db.get_user_by_id(user_id)
    session.clear()
    session["user_id"] = user["id"]
    session["password_fingerprint"] = password_fingerprint(user)


def password_error(password, confirm_password):
    """Return what is wrong with a new password, or None."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
    if password != confirm_password:
        return "Passwords do not match."
    return None


# ------------------------------------------------------------------ #
# Form and filter helpers                                             #
# ------------------------------------------------------------------ #

def parse_amount(text):
    """Return (amount, None) for a valid rupee amount, else (None, error)."""
    try:
        amount = Decimal(text.replace(",", "").strip())
    except InvalidOperation:
        return None, "Enter an amount, such as 250 or 99.50."
    if not amount.is_finite() or amount <= 0:
        return None, "Amount must be more than zero."
    if amount > MAX_AMOUNT:
        return None, f"Amount can't be more than {inr(MAX_AMOUNT)}."
    if amount != round(amount, 2):
        return None, "Use at most two decimal places."
    return float(amount), None


def read_expense_form():
    """Return (values, errors) from a submitted expense form.

    `values` holds the text as typed, for showing the form again. When there
    are no errors it can be passed straight to create_ or update_expense().
    """
    values = {
        key: request.form.get(key, "").strip()
        for key in ("title", "amount", "category", "date", "description")
    }
    errors = {}

    if not values["title"]:
        errors["title"] = "Enter a title."
    elif len(values["title"]) > MAX_TITLE_LENGTH:
        errors["title"] = f"Keep the title within {MAX_TITLE_LENGTH} characters."
    amount, error = parse_amount(values["amount"])
    if error:
        errors["amount"] = error
    if values["category"] not in db.CATEGORIES:
        errors["category"] = "Choose a category."
    day = parse_date(values["date"])
    if day is None:
        errors["date"] = "Enter a valid date."
    elif day > today():
        errors["date"] = "The date can't be in the future."
    if len(values["description"]) > MAX_DESCRIPTION_LENGTH:
        errors["description"] = (
            f"Keep the description within {MAX_DESCRIPTION_LENGTH} characters."
        )

    if not errors:
        values.update(
            amount=amount,
            date=day.isoformat(),
            description=values["description"] or None,
        )
    return values, errors


def read_date_range(default):
    """Read the period, from and to query parameters.

    Returns a dict with the period key, a label, start and end dates (None for
    all time) and an error message if a custom range was unusable, in which
    case the default period is used.
    """
    key = request.args.get("period", default)
    error = None

    if key == "custom":
        start = parse_date(request.args.get("from", ""))
        end = parse_date(request.args.get("to", ""))
        if start and end and start <= end:
            label = f"{nice_date(start)} – {nice_date(end)}"
            return dict(key=key, label=label, start=start, end=end, error=None)
        if start and end:
            error = "The start date must be on or before the end date."
        else:
            error = "Choose both a start and an end date."
        key = default
    elif key != "all" and key not in FILTER_PERIODS:
        key = default

    if key == "all":
        return dict(key=key, label="All time", start=None, end=None, error=error)
    start, end = period_range(*locate(key, today()))
    return dict(key=key, label=FILTER_PERIODS[key], start=start, end=end, error=error)


def spent_between(user_id, start, end):
    return db.summarize_expenses(user_id, start.isoformat(), end.isoformat())["total"]


def last_six_months(spent):
    """Return (first day, total) for six months, given a spent(start, end)."""
    months = [add_months(today(), i) for i in range(-5, 1)]
    return [(day, spent(*period_range("month", day))) for day in months]


def sample_rows(start, end):
    """Return the visitors' made-up expenses in a range, newest first."""
    # The samples count back from today, so any range sees the same expenses.
    rows = [row for row in sample_expenses(start, today()) if row[0] <= end]
    return sorted(rows, key=lambda row: row[0], reverse=True)


def spending(user_id, start, end):
    """Return ({date: total}, category rows) for a range.

    With no user, the figures are made-up sample data instead.
    """
    if user_id is not None:
        iso_range = (start.isoformat(), end.isoformat())
        daily = {
            date.fromisoformat(row["date"]): row["total"]
            for row in db.get_daily_totals(user_id, *iso_range)
        }
        return daily, db.get_category_totals(user_id, *iso_range)
    daily, totals = Counter(), Counter()
    for day, category, amount in sample_rows(start, end):
        daily[day] += amount
        totals[category] += amount
    return daily, [
        {"category": category, "total": total}
        for category, total in totals.most_common()
    ]


# ------------------------------------------------------------------ #
# Public pages                                                        #
# ------------------------------------------------------------------ #

def spending_insights(user_id):
    """Return daily, weekly and monthly views of a user's spending.

    With no user, the views show made-up sample data instead.
    """
    now = today()
    this_week = period_range("week", now)[0]
    # The length of each range makes bucket_totals() use days, weeks and months.
    ranges = [
        ("Daily", "Today", "Yesterday", "Last 14 days", now - timedelta(days=13)),
        ("Weekly", "This week", "Last week", "Last 8 weeks", this_week - timedelta(weeks=7)),
        ("Monthly", "This month", "Last month", "Last 6 months", add_months(now, -5)),
    ]
    views = []
    for name, current, previous, whole, start in ranges:
        daily, categories = spending(user_id, start, now)
        buckets = bucket_totals(daily, start, now)
        total = sum(daily.values())
        views.append({
            "name": name,
            "facts": [
                (current, buckets[-1].total),
                (previous, buckets[-2].total),
                (whole, total),
            ],
            "total": total,
            "trend": chart(buckets),
            "categories": categories,
        })
    return views


def month_board(user_id):
    """Return this month's figures for the board in the landing page's hero.

    With no user, it shows last month of the sample data, which is never thin
    the way the first days of a month are.
    """
    day = today() if user_id else locate("last-month", today())[1]
    start, end = period_range("month", day)
    categories = spending(user_id, start, end)[1]
    prev_start, prev_end = previous_to_date("month", day)
    total = sum(row["total"] for row in categories)
    previous = sum(spending(user_id, prev_start, prev_end)[0].values())

    # "November", or "1–14 Nov" while the month is still going.
    if prev_end == period_range("month", prev_start)[1]:
        previous_label = f"{prev_start:%B}"
    elif prev_end == prev_start:
        previous_label = f"1 {prev_start:%b}"
    else:
        previous_label = f"1–{prev_end.day} {prev_start:%b}"

    slices = doughnut(categories)["slices"]
    rows = sorted(slices, key=lambda row: row["total"], reverse=True)
    # There is room for five rows, so more than five end in a "3 more" row.
    shown = rows if len(rows) <= 5 else rows[:4]
    rest = rows[len(shown):]
    return {
        "month": start,
        "total": total,
        "previous": previous,
        "previous_label": previous_label,
        # No percentage without anything to compare with.
        "change": 100 * (total - previous) / previous if previous else None,
        "slices": slices,
        "rows": shown,
        "rest": {
            "count": len(rest),
            "total": sum(row["total"] for row in rest),
            "share": sum(row["share"] for row in rest),
        } if rest else None,
    }


def render_landing(budget_error=None, status=200):
    user_id = g.user["id"] if g.user else None
    board = month_board(user_id)
    page = render_template(
        "landing.html",
        categories=db.CATEGORIES,
        insights=spending_insights(user_id),
        budget=db.get_budget(user_id) if user_id else None,
        board=board,
        month_spent=board["total"] if user_id else 0,
        month=today().strftime("%B %Y"),
        budget_error=budget_error,
    )
    return page, status


@app.route("/")
def landing():
    return render_landing()


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Accounts                                                            #
# ------------------------------------------------------------------ #

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template(
            "register.html", min_length=MIN_PASSWORD_LENGTH, next=next_path()
        )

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
            next=next_path(),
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
    if len(name) > MAX_NAME_LENGTH:
        return fail(f"Name can't be longer than {MAX_NAME_LENGTH} characters.", 400)
    if len(email) > MAX_EMAIL_LENGTH or not EMAIL_PATTERN.fullmatch(email):
        return fail("Please enter a valid email address.", 400)
    error = password_error(password, confirm_password)
    if error:
        return fail(error, 400)

    # The UNIQUE constraint is the duplicate check, so simultaneous sign-ups
    # with the same email can't both get through.
    try:
        user_id = db.create_user(name, email, password)
    except sqlite3.IntegrityError:
        return fail(
            "This email is already registered.",
            409,
            url_for("login", next=next_path()),
            "Please log in.",
        )

    log_in(user_id)
    flash("Your account is ready. Add your first expense to get started.")
    return redirect(next_path() or url_for("dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        if g.user:
            return redirect(next_path() or url_for("dashboard"))
        return render_template("login.html", next=next_path())

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    def fail(error, status):
        page = render_template(
            "login.html", error=error, email=email, next=next_path()
        )
        return page, status

    if not (email and password):
        return fail("Email and password are required.", 400)

    attempt = (email, request.remote_addr)
    if db.count_failed_logins(*attempt, LOGIN_WINDOW_MINUTES) >= MAX_LOGIN_FAILURES:
        return fail(
            "Too many failed attempts. Please try again in "
            f"{LOGIN_WINDOW_MINUTES} minutes.",
            429,
        )

    user = db.get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        db.record_failed_login(*attempt, LOGIN_WINDOW_MINUTES)
        return fail("Invalid email or password.", 401)

    db.clear_failed_logins(*attempt)
    log_in(user["id"])
    return redirect(next_path() or url_for("dashboard"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.")
    return redirect(url_for("login"))


def render_profile(error_form=None, error=None, status=200):
    """Show the profile page, with an error beside the form that failed."""
    page = render_template(
        "profile.html",
        summary=db.summarize_expenses(g.user["id"]),
        budget=db.get_budget(g.user["id"]),
        min_length=MIN_PASSWORD_LENGTH,
        max_name_length=MAX_NAME_LENGTH,
        error_form=error_form,
        error=error,
    )
    return page, status


@app.route("/profile")
@login_required
def profile():
    return render_profile()


@app.route("/profile/name", methods=["POST"])
@login_required
def update_name():
    name = request.form.get("name", "").strip()
    if not name:
        return render_profile("name", "Enter your name.", 400)
    if len(name) > MAX_NAME_LENGTH:
        return render_profile(
            "name", f"Name can't be longer than {MAX_NAME_LENGTH} characters.", 400
        )
    db.update_user_name(g.user["id"], name)
    flash("Your name has been updated.")
    return redirect(url_for("profile"))


@app.route("/profile/password", methods=["POST"])
@login_required
def update_password():
    password = request.form.get("password", "")
    if not check_password_hash(
        g.user["password_hash"], request.form.get("current_password", "")
    ):
        return render_profile("password", "Your current password is incorrect.", 400)
    error = password_error(password, request.form.get("confirm_password", ""))
    if error:
        return render_profile("password", error, 400)
    db.update_user_password(g.user["id"], password)
    log_in(g.user["id"])  # other devices are signed out; this one stays in
    flash("Your password has been changed.")
    return redirect(url_for("profile"))


@app.route("/profile/budget", methods=["POST"])
@login_required
def update_budget():
    """Save the budget form, which is on both the profile and landing pages."""
    on_landing = request.form.get("page") == "landing"
    done = url_for("landing", _anchor="budget") if on_landing else url_for("profile")
    text = request.form.get("monthly_budget", "").strip()
    if not text:
        db.set_budget(g.user["id"], None)
        flash("Your monthly budget has been removed.")
        return redirect(done)
    amount, error = parse_amount(text)
    if error:
        if on_landing:
            return render_landing(error, 400)
        return render_profile("budget", error, 400)
    db.set_budget(g.user["id"], amount)
    flash("Your monthly budget has been saved.")
    return redirect(done)


# ------------------------------------------------------------------ #
# Dashboard                                                           #
# ------------------------------------------------------------------ #

def chart(buckets):
    """Return what the column chart macro needs to draw some buckets."""
    ticks = axis_ticks(max(bucket.total for bucket in buckets))
    return {
        "buckets": buckets,
        "ticks": ticks,
        "top": ticks[-1] or 1,
        "label_every": math.ceil(len(buckets) / 7),
    }


def doughnut(categories):
    """Return what the doughnut macro needs to draw some category rows.

    Slices keep the order of db.CATEGORIES, not their size, so a category has
    the same color and neighbors whatever the dates.
    """
    total = sum(row["total"] for row in categories)
    slices, offset = [], 0
    for row in sorted(categories, key=lambda row: db.CATEGORIES.index(row["category"])):
        share = 100 * row["total"] / total
        slices.append({
            "category": row["category"],
            "slot": db.CATEGORIES.index(row["category"]) + 1,
            "total": row["total"],
            "share": share,
            "offset": offset,
        })
        offset += share
    return {"slices": slices, "total": total}


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = g.user["id"]
    now = today()

    # Overview: fixed calendar periods, whatever range is selected below.
    overview = [
        (label, spent_between(user_id, *period_range(key, now)))
        for key, label in PERIODS.items()
    ]
    month_start, month_end = period_range("month", now)
    budget = db.get_budget(user_id)
    month_spent = spent_between(user_id, month_start, month_end)

    months = last_six_months(lambda *days: spent_between(user_id, *days))

    # Everything else follows the selected range.
    selected = read_date_range(default="month")
    if selected["key"] == "all":
        first = db.get_expenses(user_id, sort="oldest", limit=1)
        selected["start"] = parse_date(first[0]["date"]) if first else month_start
        selected["end"] = now
    start, end = selected["start"], selected["end"]
    iso_range = (start.isoformat(), end.isoformat())

    summary = db.summarize_expenses(user_id, *iso_range)
    daily, categories = spending(user_id, start, end)
    comparison = None
    if selected["key"] in FILTER_PERIODS:
        prev_start, prev_end = previous_to_date(*locate(selected["key"], now))
        comparison = {
            "start": prev_start,
            "end": prev_end,
            "total": spent_between(user_id, prev_start, prev_end),
        }
    # Average over the days so far, not days that haven't happened yet.
    days = max((min(end, now) - start).days + 1, 1)

    return render_template(
        "dashboard.html",
        overview=overview,
        budget=budget,
        month_spent=month_spent,
        months=months,
        periods={**FILTER_PERIODS, "all": "All time"},
        selected=selected,
        summary=summary,
        daily_average=summary["total"] / days,
        comparison=comparison,
        categories=categories,
        trend=chart(bucket_totals(daily, start, end)),
        transactions=db.get_expenses(user_id, *iso_range, limit=6),
    )


# ------------------------------------------------------------------ #
# Insights                                                            #
# ------------------------------------------------------------------ #

@app.route("/insights")
def insights():
    """Analyze the user's spending, or show visitors how it looks on samples."""
    user_id = g.user["id"] if g.user else None
    now = today()

    def spent(start, end):
        return sum(spending(user_id, start, end)[0].values())

    selected = read_date_range(default="month")
    if selected["key"] == "all":
        first = db.get_expenses(user_id, sort="oldest", limit=1) if user_id else []
        selected["start"] = parse_date(first[0]["date"]) if first else add_months(now, -11)
        selected["end"] = now
    start, end = selected["start"], selected["end"]

    daily, categories = spending(user_id, start, end)
    total = sum(daily.values())
    if user_id:
        recent = db.get_expenses(user_id, start.isoformat(), end.isoformat(), limit=6)
        count = db.summarize_expenses(user_id, start.isoformat(), end.isoformat())["count"]
    else:
        rows = sample_rows(start, end)
        count = len(rows)
        recent = [
            {"date": day.isoformat(), "category": category, "amount": amount}
            for day, category, amount in rows[:6]
        ]

    # Leave out days that haven't happened yet, and keep long ranges readable by
    # showing their latest days and weeks.
    last = min(end, now) if start <= now else end
    trends = [
        (title, chart(bucket_totals(daily, max(start, earliest), last, unit)),
         max(start, earliest), last, earliest > start)
        for title, unit, earliest in (
            ("Daily trend", "day", last - timedelta(days=30)),
            ("Weekly trend", "week",
             period_range("week", last)[0] - timedelta(weeks=25)),
        )
    ]

    month_start = period_range("month", now)[0]
    prev_start, prev_end = previous_to_date("month", now)
    month_total, prev_total = spent(month_start, now), spent(prev_start, prev_end)

    return render_template(
        "insights.html",
        periods={**FILTER_PERIODS, "all": "All time"},
        selected=selected,
        total=total,
        count=count,
        daily_average=total / ((last - start).days + 1),
        categories=categories,
        doughnut=doughnut(categories),
        trends=trends,
        recent=recent,
        months=last_six_months(spent),
        month={"start": month_start, "end": now, "total": month_total},
        previous={"start": prev_start, "end": prev_end, "total": prev_total},
    )


# ------------------------------------------------------------------ #
# Expenses                                                            #
# ------------------------------------------------------------------ #

@app.route("/expenses")
@login_required
def expenses():
    selected = read_date_range(default="all")
    category = request.args.get("category")
    if category not in db.CATEGORIES:
        category = None
    search = request.args.get("q", "").strip()[:MAX_DESCRIPTION_LENGTH]
    sort = request.args.get("sort")
    if sort not in db.EXPENSE_SORTS:
        sort = "newest"

    matching = {
        "start": selected["start"] and selected["start"].isoformat(),
        "end": selected["end"] and selected["end"].isoformat(),
        "category": category,
        "search": search,
    }
    summary = db.summarize_expenses(g.user["id"], **matching)
    pages = max(math.ceil(summary["count"] / EXPENSES_PER_PAGE), 1)
    # The breakdown and chart cover every matching expense, not just this page.
    daily = {
        date.fromisoformat(row["date"]): row["total"]
        for row in db.get_daily_totals(g.user["id"], **matching)
    }
    trend = None
    if daily:
        trend = chart(bucket_totals(
            daily, selected["start"] or min(daily), selected["end"] or max(daily)
        ))
    page = min(max(request.args.get("page", 1, type=int), 1), pages)

    # Query parameters that keep the current view when changing dates or page.
    keep = {"q": search or None, "category": category, "sort": sort}
    query = {**keep, "period": selected["key"]}
    if selected["key"] == "custom":
        query.update({"from": matching["start"], "to": matching["end"]})

    return render_template(
        "expenses.html",
        expenses=db.get_expenses(
            g.user["id"],
            **matching,
            sort=sort,
            limit=EXPENSES_PER_PAGE,
            offset=(page - 1) * EXPENSES_PER_PAGE,
        ),
        summary=summary,
        breakdown=db.get_category_totals(g.user["id"], **matching),
        trend=trend,
        page=page,
        pages=pages,
        keep=keep,
        query=query,
        selected=selected,
        periods={"all": "All time", **FILTER_PERIODS},
        categories=db.CATEGORIES,
        filtered=bool(search or category or selected["key"] != "all"),
    )


def render_expense_form(values, errors, expense_id=None):
    page = render_template(
        "expense_form.html",
        values=values,
        errors=errors,
        expense_id=expense_id,
        categories=db.CATEGORIES,
        max_date=today().isoformat(),
        max_title=MAX_TITLE_LENGTH,
        max_description=MAX_DESCRIPTION_LENGTH,
    )
    return page, 400 if errors else 200


def get_own_expense(expense_id):
    """Return the logged-in user's expense, or answer 404."""
    if expense_id >= 2**63:  # more than SQLite can store
        abort(404)
    expense = db.get_expense(g.user["id"], expense_id)
    if expense is None:
        abort(404)
    return expense


@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    if request.method == "GET":
        return render_expense_form({"date": today().isoformat()}, {})
    values, errors = read_expense_form()
    if errors:
        return render_expense_form(values, errors)
    db.create_expense(g.user["id"], **values)
    flash(f"Added {inr(values['amount'])} for {values['category']}.")
    return redirect(url_for("expenses"))


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    expense = get_own_expense(id)
    if request.method == "GET":
        # Expenses from before titles existed start with the name they are listed by.
        title = expense["title"] or expense["description"] or expense["category"]
        values = {
            **expense,
            "amount": f"{expense['amount']:.2f}",
            "title": title[:MAX_TITLE_LENGTH],
        }
        return render_expense_form(values, {}, id)
    values, errors = read_expense_form()
    if errors:
        return render_expense_form(values, errors, id)
    if not db.update_expense(g.user["id"], id, **values):
        abort(404)
    flash("Expense updated.")
    return redirect(url_for("expenses"))


@app.route("/expenses/<int:id>/delete", methods=["GET", "POST"])
@login_required
def delete_expense(id):
    """GET asks for confirmation; only POST deletes."""
    expense = get_own_expense(id)
    if request.method == "GET":
        return render_template("expense_delete.html", expense=expense)
    if not db.delete_expense(g.user["id"], id):
        abort(404)
    flash(f"Deleted {inr(expense['amount'])} for {expense['category']}.")
    return redirect(url_for("expenses"))


if __name__ == "__main__":
    app.run(debug=not PRODUCTION, port=5001)
