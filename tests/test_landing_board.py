"""The board in the landing page's hero."""
import re
from contextlib import closing
from datetime import date

import pytest

import app as app_module
from conftest import Browser
from database import db


def add(user, amount, day, category="Food"):
    return db.create_expense(user.user_id, amount, category, day, None)


def board(browser):
    """Read the board as a reader would see it."""
    html = re.search(r'<section class="dashboard__card".*?</section>', browser.get("/").text, re.S)[0]

    def text(name):
        found = re.search(rf'<(\w+) class="{name}[^"]*">(.*?)</\1>\s*(?:</div>|<h2|<strong|<span|$)', html, re.S)
        return " ".join(re.sub(r"<[^>]+>", " ", found[2]).split()) if found else None

    trend = re.search(r'class="dashboard__trend[^>]*>(.*?)</span>\s*</div>', html, re.S)[1]
    return {
        "html": html,
        "label": text("dashboard__label"),
        "month": re.search(r"<h2[^>]*>([^<]+)<", html)[1],
        "total": re.search(r'dashboard__total">([^<]+)<', html)[1],
        "center": re.search(r"<strong[^>]*>(₹[^<]+)<", html)[1],
        "trend": " ".join(re.sub(r"<[^>]+>", " ", trend).split()),
        "rows": re.findall(
            r'dashboard__name">([^<]+)<.*?dashboard__amount">([^<]+)<.*?dashboard__percent">([^<]+)<',
            html, re.S),
        "arcs": [(int(slot), float(length)) for slot, length in
                 re.findall(r'--series-(\d)\)" stroke-dasharray="([\d.]+)', html)],
    }


def test_board_matches_the_users_records(user, other_user, fixed_today):
    # Today is 14 May 2026.
    add(user, 4500, "2026-05-01", "Bills")
    add(user, 3000, "2026-05-14", "Food")
    add(user, 200, "2026-05-10", "Food")
    add(user, 2300, "2026-05-02", "Health")
    add(user, 8000, "2026-04-14", "Shopping")
    add(user, 999, "2026-04-15", "Shopping")  # later than the same day last month
    add(user, 777, "2025-05-14", "Shopping")  # the same month last year
    add(other_user, 50000, "2026-05-14", "Transport")

    seen = board(user)
    assert seen["label"] == "Your spending" and "Sample" not in seen["html"]
    assert seen["month"] == "May 2026"
    assert seen["total"] == seen["center"] == "₹10,000.00"
    assert seen["trend"] == "↑ Up 25.0% vs 1–14 Apr"
    assert seen["rows"] == [
        ("Bills", "₹4,500.00", "45.0%"), ("Food", "₹3,200.00", "32.0%"), ("Health", "₹2,300.00", "23.0%")]
    # Arcs follow db.CATEGORIES and are as long as the shares, less the gap.
    assert seen["arcs"] == [(1, 31.4), (3, 44.4), (4, 22.4)]
    assert board(other_user)["total"] == "₹50,000.00"


def test_board_follows_adds_edits_and_deletes(user, fixed_today):
    def post(url, **changes):
        form = dict(title="Tea", amount="100", category="Food", date="2026-05-10", description="")
        assert user.post(url, **{**form, **changes}).location == "/expenses"

    add(user, 100, "2026-04-10")
    post("/expenses/add")
    assert (board(user)["total"], board(user)["trend"]) == ("₹100.00", "Same as 1–14 Apr")
    id = db.get_expenses(user.user_id)[0]["id"]
    post(f"/expenses/{id}/edit", amount="50", category="Bills")
    seen = board(user)
    assert seen["rows"] == [("Bills", "₹50.00", "100.0%")]
    assert seen["trend"] == "↓ Down 50.0% vs 1–14 Apr"
    assert seen["arcs"] == [(3, 100)]
    post(f"/expenses/{id}/edit", date="2026-04-01")  # moves it to last month
    assert board(user)["total"] == "₹0.00"
    user.post(f"/expenses/{id}/delete")
    assert board(user)["trend"] == "↓ Down 100.0% vs 1–14 Apr"


def test_empty_boards(user, fixed_today):
    seen = board(user)
    assert seen["total"] == seen["center"] == "₹0.00"
    assert seen["rows"] == seen["arcs"] == []
    assert "No expenses this month" in seen["html"] and "%" not in seen["trend"]
    # Nothing to compare with is not a 100% rise.
    add(user, 10, "2026-05-01")
    assert board(user)["trend"] == "Nothing spent 1–14 Apr"


def test_board_folds_small_categories(user, fixed_today):
    for amount, category in zip((70, 60, 50, 40, 30, 20, 0.5), db.CATEGORIES):
        add(user, amount, "2026-05-01", category)
    seen = board(user)
    assert [name for name, *_ in seen["rows"]] == ["Food", "Transport", "Bills", "Health", "3 more"]
    assert seen["rows"][-1][1:] == ("₹50.50", "18.7%") and len(seen["arcs"]) == 7


def test_tiny_shares_are_not_shown_as_zero(user, fixed_today):
    add(user, 99999, "2026-05-01", "Bills")
    add(user, 1, "2026-05-01", "Food")
    assert board(user)["rows"][1] == ("Food", "₹1.00", "&lt;0.1%")


@pytest.mark.parametrize("day, label", [
    (date(2026, 5, 1), "1 Apr"), (date(2026, 5, 2), "1–2 Apr"),
    (date(2026, 5, 31), "April"), (date(2026, 3, 30), "February"), (date(2026, 1, 9), "1–9 Dec"),
])
def test_comparison_dates(app, monkeypatch, day, label):
    monkeypatch.setattr(app_module, "today", lambda: day)
    user_id = db.create_user("A", "a@example.com", "x")
    assert app_module.month_board(user_id)["previous_label"] == label


def test_visitors_see_a_labelled_preview(other_user, monkeypatch):
    db.create_expense(other_user.user_id, 123456, "Food", "2026-04-20", "Secret")
    for day in (date(2026, 5, 1), date(2026, 5, 14)):  # full on the 1st too
        monkeypatch.setattr(app_module, "today", lambda: day)
        seen = board(Browser())
        assert seen["label"] == "Dashboard Preview · Sample data"
        assert seen["month"] == "April 2026" and len(seen["rows"]) == 5
        assert "1,23,456" not in seen["html"] and "Your spending" not in seen["html"]
        assert 'href="/register"' in seen["html"] and 'href="/login"' in seen["html"]


def test_viewing_the_board_changes_nothing(user):
    add(user, 5, "2026-05-01")

    def dump():
        with closing(db.get_db()) as conn:
            return list(conn.iterdump())

    before = dump()
    board(user)
    assert dump() == before
