import re
from datetime import date, timedelta

import pytest

from database import db
from periods import today

FORM = dict(amount="250.50", category="Food", date="2026-05-10", description="Lunch")


def rows(user):
    return [tuple(row)[2:6] for row in db.get_expenses(user.user_id)]


def add(user, amount, day, category="Food", description=None):
    return db.create_expense(user.user_id, amount, category, day, description)


def test_add_edit_and_delete(user):
    response = user.post("/expenses/add", **FORM)
    assert response.location == "/expenses"
    assert rows(user) == [(250.5, "Food", "2026-05-10", "Lunch")]
    page = user.get("/expenses").text
    assert "Lunch" in page and "₹250.50" in page and "Added ₹250.50 for Food." in page

    id = db.get_expenses(user.user_id)[0]["id"]
    form = user.get(f"/expenses/{id}/edit").text
    assert 'value="250.50"' in form and 'value="Lunch"' in form
    assert "<option selected>Food</option>" in form
    changed = dict(amount="1,300", category="Bills", date="2026-05-11", description="")
    assert user.post(f"/expenses/{id}/edit", **changed).location == "/expenses"
    assert rows(user) == [(1300.0, "Bills", "2026-05-11", None)]

    assert "Delete this expense?" in user.get(f"/expenses/{id}/delete").text
    assert len(rows(user)) == 1  # GET only asks
    assert user.post(f"/expenses/{id}/delete").location == "/expenses"
    assert rows(user) == []
    assert user.post(f"/expenses/{id}/delete").status_code == 404


@pytest.mark.parametrize("change, message", [
    ({"amount": ""}, "Enter an amount"),
    ({"amount": "abc"}, "Enter an amount"),
    ({"amount": "0"}, "more than zero"),
    ({"amount": "-5"}, "more than zero"),
    ({"amount": "NaN"}, "more than zero"),
    ({"amount": "Infinity"}, "more than zero"),
    ({"amount": "1.234"}, "two decimal places"),
    ({"amount": "1e-999999"}, "two decimal places"),
    ({"amount": "100000000"}, "₹9,99,99,999.99"),
    ({"amount": "1e999999"}, "₹9,99,99,999.99"),
    ({"category": ""}, "Choose a category."),
    ({"category": "Nonsense"}, "Choose a category."),
    ({"date": ""}, "Enter a valid date."),
    ({"date": "2026-02-30"}, "Enter a valid date."),
    ({"date": "1026-02-03"}, "Enter a valid date."),
    ({"date": (today() + timedelta(days=1)).isoformat()}, "in the future"),
    ({"description": "x" * 201}, "200 characters"),
])
def test_invalid_expenses_are_not_saved(user, change, message):
    id = add(user, 10, "2026-05-01")
    for url in ("/expenses/add", f"/expenses/{id}/edit"):
        response = user.post(url, **{**FORM, **change})
        assert response.status_code == 400
        assert message in response.text
    assert rows(user) == [(10.0, "Food", "2026-05-01", None)]


def test_today_is_accepted(user):
    assert user.post("/expenses/add", **{**FORM, "date": today().isoformat()}).status_code == 302


def test_users_cannot_reach_each_others_expenses(user, other_user):
    id = add(user, 99, "2026-05-01", description="Private gift")
    for page in ("/expenses", "/expenses?q=Private", "/dashboard?period=all"):
        assert "Private gift" in user.get(page).text
        assert "Private gift" not in other_user.get(page).text
    for action in ("edit", "delete"):
        assert other_user.get(f"/expenses/{id}/{action}").status_code == 404
        assert other_user.post(f"/expenses/{id}/{action}", **FORM).status_code == 404
    # The helpers check ownership themselves too.
    assert not db.update_expense(other_user.user_id, id, 1, "Food", "2026-05-01", None)
    assert not db.delete_expense(other_user.user_id, id)
    assert rows(user) == [(99.0, "Food", "2026-05-01", "Private gift")]


def test_ids_too_big_for_sqlite_are_404(user):
    assert user.get(f"/expenses/{2**63}/edit").status_code == 404


def listed(user, query=""):
    return re.findall(r'entry-title">([^<]*)<', user.get("/expenses" + query).text)


def test_search_filter_and_sort(user, fixed_today):
    add(user, 100, "2026-05-14", "Food", "Tea")
    add(user, 300, "2026-05-01", "Bills", "Water bill 50% off")
    add(user, 200, "2026-04-30", "Bills", "Rent_share")
    add(user, 400, "2025-12-31", "Shopping", "Boots!")

    assert listed(user) == ["Tea", "Water bill 50% off", "Rent_share", "Boots!"]
    assert listed(user, "?sort=oldest") == ["Boots!", "Rent_share", "Water bill 50% off", "Tea"]
    assert listed(user, "?sort=highest") == ["Boots!", "Water bill 50% off", "Rent_share", "Tea"]
    assert listed(user, "?sort=lowest") == ["Tea", "Rent_share", "Water bill 50% off", "Boots!"]
    assert listed(user, "?category=Bills") == ["Water bill 50% off", "Rent_share"]
    assert listed(user, "?q=tea") == ["Tea"]
    assert listed(user, "?q=shopping") == ["Boots!"]  # searches category names too
    assert listed(user, "?q=%25") == ["Water bill 50% off"]  # % and _ are plain text
    assert listed(user, "?q=_") == ["Rent_share"]
    assert listed(user, "?q=!") == ["Boots!"]
    assert listed(user, "?period=month") == ["Tea", "Water bill 50% off"]
    assert listed(user, "?period=month&category=Bills&q=water") == ["Water bill 50% off"]
    assert listed(user, "?period=custom&from=2026-04-30&to=2026-05-01") == [
        "Water bill 50% off", "Rent_share"]
    assert "2 expenses found, ₹500.00 in total" in user.get("/expenses?category=Bills").text
    # Unknown values fall back to the defaults.
    assert len(listed(user, "?sort=id;DROP&category=x&period=y&page=zz")) == 4
    assert "No matching expenses" in user.get("/expenses?q=zebra").text


def test_unusable_custom_ranges_are_explained(user):
    for url in ("/expenses", "/dashboard"):
        assert "on or before" in user.get(url + "?period=custom&from=2026-02-02&to=2026-02-01").text
        for query in ("", "&from=2026-02-02", "&from=x&to=2026-02-02"):
            assert "both a start and an end date" in user.get(url + "?period=custom" + query).text


def test_pagination_keeps_the_filters(user):
    for i in range(45):
        add(user, i + 1, "2026-01-01", "Food" if i < 41 else "Bills", f"Item {i}")
    first = user.get("/expenses?category=Food&sort=oldest")
    assert "41 expenses found" in first.text and "Page 1 of 3" in first.text
    next_link = re.search(r'href="([^"]+)">Next', first.text)[1].replace("&amp;", "&")
    seen = listed(user, "?category=Food&sort=oldest")
    second = user.get(next_link).text
    assert "Page 2 of 3" in second
    seen += re.findall(r'entry-title">([^<]*)<', second)
    seen += listed(user, "?category=Food&sort=oldest&page=99")  # clamped to the last page
    assert seen == [f"Item {i}" for i in range(41)]


def test_descriptions_are_escaped(user):
    add(user, 5, "2026-05-01", description="<script>alert(1)</script>")
    for page in ("/expenses", "/dashboard?period=all"):
        text = user.get(page).text
        assert "<script>alert" not in text and "&lt;script&gt;alert" in text
