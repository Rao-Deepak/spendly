import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).resolve().parent.parent / "expense_tracker.db"

CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)


def get_db():
    """Open a SQLite connection. The caller is responsible for closing it."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create the tables if they don't exist. Safe to call repeatedly."""
    # sqlite3's own context manager commits or rolls back but never closes,
    # hence closing() as well.
    with closing(get_db()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                name          TEXT NOT NULL,
                email         TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS expenses (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL,
                amount      REAL NOT NULL,
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                description TEXT,
                created_at  TEXT DEFAULT (datetime('now')),
                title       TEXT,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        # Databases from before titles existed. Old expenses keep a NULL title
        # and are listed by their description or category instead.
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(expenses)")]
        if "title" not in columns:
            conn.execute("ALTER TABLE expenses ADD COLUMN title TEXT")
        # Failed logins only; see record_failed_login().
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS login_attempts (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                email        TEXT NOT NULL,
                ip_address   TEXT NOT NULL,
                attempted_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS budgets (
                user_id        INTEGER PRIMARY KEY,
                monthly_amount REAL NOT NULL CHECK (monthly_amount > 0),
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_expenses_user_date "
            "ON expenses (user_id, date)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_login_attempts_lookup "
            "ON login_attempts (email, ip_address, attempted_at)"
        )


# ------------------------------------------------------------------ #
# Users                                                               #
# ------------------------------------------------------------------ #

def create_user(name, email, password):
    """Insert a user with a hashed password and return the new id.

    Raises sqlite3.IntegrityError if the email is already registered.
    """
    with closing(get_db()) as conn, conn:
        return conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        ).lastrowid


def get_user_by_email(email):
    """Return the user row for an email, or None."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()


def get_user_by_id(user_id):
    """Return the user row for an id, or None."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()


def update_user_name(user_id, name):
    with closing(get_db()) as conn, conn:
        conn.execute("UPDATE users SET name = ? WHERE id = ?", (name, user_id))


def update_user_password(user_id, password):
    with closing(get_db()) as conn, conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (generate_password_hash(password), user_id),
        )


# ------------------------------------------------------------------ #
# Login attempts                                                      #
# ------------------------------------------------------------------ #

def count_failed_logins(email, ip_address, minutes):
    """Count failed logins for an email and IP address in the last minutes."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM login_attempts WHERE email = ? "
            "AND ip_address = ? AND attempted_at > datetime('now', ?)",
            (email, ip_address, f"-{minutes} minutes"),
        ).fetchone()[0]


def record_failed_login(email, ip_address, minutes):
    """Store a failed login and drop every record older than the window."""
    with closing(get_db()) as conn, conn:
        conn.execute(
            "DELETE FROM login_attempts WHERE attempted_at <= datetime('now', ?)",
            (f"-{minutes} minutes",),
        )
        conn.execute(
            "INSERT INTO login_attempts (email, ip_address) VALUES (?, ?)",
            (email, ip_address),
        )


def clear_failed_logins(email, ip_address):
    with closing(get_db()) as conn, conn:
        conn.execute(
            "DELETE FROM login_attempts WHERE email = ? AND ip_address = ?",
            (email, ip_address),
        )


# ------------------------------------------------------------------ #
# Expenses                                                            #
#                                                                     #
# Every function takes the user's id and only touches that user's rows. #
# Dates are ISO strings (YYYY-MM-DD), and ranges include both ends.   #
# ------------------------------------------------------------------ #

# ORDER BY can't be a query parameter, so sort keys map to fixed clauses.
EXPENSE_SORTS = {
    "newest": " ORDER BY date DESC, id DESC",
    "oldest": " ORDER BY date, id",
    "highest": " ORDER BY amount DESC, date DESC, id DESC",
    "lowest": " ORDER BY amount, date DESC, id DESC",
}

# A filter that is None matches everything.
_EXPENSE_FILTER = """
    WHERE user_id = :user_id
      AND (:start IS NULL OR date >= :start)
      AND (:end IS NULL OR date <= :end)
      AND (:category IS NULL OR category = :category)
      AND (:pattern IS NULL
           OR title LIKE :pattern ESCAPE '!'
           OR description LIKE :pattern ESCAPE '!'
           OR category LIKE :pattern ESCAPE '!')
"""


def _filter_params(user_id, start, end, category, search):
    pattern = None
    if search:
        # Escape LIKE's wildcards so "50%" searches for the text "50%".
        for char in "!%_":
            search = search.replace(char, "!" + char)
        pattern = f"%{search}%"
    return {
        "user_id": user_id,
        "start": start,
        "end": end,
        "category": category,
        "pattern": pattern,
    }


def get_expenses(user_id, start=None, end=None, category=None, search=None,
                 sort="newest", limit=-1, offset=0):
    """Return a user's matching expenses. A limit of -1 means no limit."""
    params = _filter_params(user_id, start, end, category, search)
    params.update(limit=limit, offset=offset)
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT * FROM expenses" + _EXPENSE_FILTER + EXPENSE_SORTS[sort]
            + " LIMIT :limit OFFSET :offset",
            params,
        ).fetchall()


def summarize_expenses(user_id, start=None, end=None, category=None, search=None):
    """Return a row with the count and total of a user's matching expenses."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT COUNT(*) AS count, COALESCE(SUM(amount), 0) AS total "
            "FROM expenses" + _EXPENSE_FILTER,
            _filter_params(user_id, start, end, category, search),
        ).fetchone()


def get_category_totals(user_id, start=None, end=None, category=None, search=None):
    """Return (category, count, total) rows, largest total first."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT category, COUNT(*) AS count, SUM(amount) AS total "
            "FROM expenses" + _EXPENSE_FILTER
            + " GROUP BY category ORDER BY total DESC, category",
            _filter_params(user_id, start, end, category, search),
        ).fetchall()


def get_daily_totals(user_id, start=None, end=None, category=None, search=None):
    """Return (date, total) rows for the days that have matching expenses."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT date, SUM(amount) AS total FROM expenses"
            + _EXPENSE_FILTER + " GROUP BY date ORDER BY date",
            _filter_params(user_id, start, end, category, search),
        ).fetchall()


def get_expense(user_id, expense_id):
    """Return one of the user's expenses, or None."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).fetchone()


def create_expense(user_id, amount, category, date, description, title=None):
    """Insert an expense and return its id."""
    with closing(get_db()) as conn, conn:
        return conn.execute(
            "INSERT INTO expenses "
            "(user_id, amount, category, date, description, title) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, amount, category, date, description, title),
        ).lastrowid


def update_expense(user_id, expense_id, amount, category, date, description, title):
    """Update one of the user's expenses. Return False if it isn't theirs."""
    with closing(get_db()) as conn, conn:
        return conn.execute(
            "UPDATE expenses SET amount = ?, category = ?, date = ?, "
            "description = ?, title = ? WHERE id = ? AND user_id = ?",
            (amount, category, date, description, title, expense_id, user_id),
        ).rowcount == 1


def delete_expense(user_id, expense_id):
    """Delete one of the user's expenses. Return False if it isn't theirs."""
    with closing(get_db()) as conn, conn:
        return conn.execute(
            "DELETE FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id),
        ).rowcount == 1


# ------------------------------------------------------------------ #
# Budgets                                                             #
# ------------------------------------------------------------------ #

def get_budget(user_id):
    """Return the user's monthly budget, or None if they haven't set one."""
    with closing(get_db()) as conn:
        row = conn.execute(
            "SELECT monthly_amount FROM budgets WHERE user_id = ?", (user_id,)
        ).fetchone()
    return row["monthly_amount"] if row else None


def set_budget(user_id, amount):
    """Set the user's monthly budget, or remove it if the amount is None."""
    with closing(get_db()) as conn, conn:
        if amount is None:
            conn.execute("DELETE FROM budgets WHERE user_id = ?", (user_id,))
        else:
            conn.execute(
                "INSERT INTO budgets (user_id, monthly_amount) VALUES (?, ?) "
                "ON CONFLICT (user_id) DO UPDATE "
                "SET monthly_amount = excluded.monthly_amount",
                (user_id, amount),
            )


# ------------------------------------------------------------------ #
# Demo data                                                           #
# ------------------------------------------------------------------ #

def seed_db():
    """Insert a demo user and sample expenses, unless any user already exists."""
    samples = [
        (450.0, "Food", "Groceries"),
        (180.0, "Transport", "Metro card top-up"),
        (1850.0, "Bills", "Electricity bill"),
        (620.0, "Health", "Pharmacy"),
        (499.0, "Entertainment", "Movie tickets"),
        (1299.0, "Shopping", "Cotton shirt"),
        (250.0, "Other", "Gift wrapping"),
        (385.5, "Food", "Dinner with friends"),
    ]

    with closing(get_db()) as conn, conn:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return

        user_id = conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        ).lastrowid

        # Spread the dates from the 1st of this month up to today.
        today = date.today()
        last = len(samples) - 1
        rows = [
            (
                user_id,
                amount,
                category,
                today.replace(day=1 + i * (today.day - 1) // last).isoformat(),
                title,
            )
            for i, (amount, category, title) in enumerate(samples)
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, title) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
