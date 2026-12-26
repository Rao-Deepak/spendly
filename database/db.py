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
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )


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


def get_expenses(user_id):
    """Return a user's expenses, newest first."""
    with closing(get_db()) as conn:
        return conn.execute(
            "SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC, id DESC",
            (user_id,),
        ).fetchall()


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
                description,
            )
            for i, (amount, category, description) in enumerate(samples)
        ]
        conn.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
