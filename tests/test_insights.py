import re

import pytest

from conftest import Browser
from database import db


def add(user, amount, day, category="Food"):
    db.create_expense(user.user_id, amount, category, day, None)


def hero(page):
    return re.search(r'hero-number">([^<]+)<', page)[1]


def money(text):
    return float(text.replace("₹", "").replace(",", ""))


def categories(page):
    """The category bars, which come before the monthly ones."""
    rows = re.findall(r'hbar-label"><svg.*?</svg>([^<]+)</span>.*?hbar-value">(₹[\d,.]+)', page, re.S)
    return {name: money(total) for name, total in rows}


def shares(page):
    legend = re.search(r'<ul class="doughnut-legend">.*?</ul>', page, re.S)[0]
    return re.findall(r"</span>(\w+)<span>([\d.]+)%", legend)


def test_cards_open_the_features(user):
    visitor = Browser()
    for browser in (visitor, user):
        cards = re.findall(r'<a class="feature-card" href="([^"]+)"', browser.get("/").text)
        assert cards == ["/expenses/add", "/insights", "/expenses?period=month"]
    assert [user.get(url).status_code for url in cards] == [200, 200, 200]
    assert visitor.get("/expenses/add").location == "/login?next=/expenses/add"
    assert visitor.get("/insights").status_code == 200
    assert visitor.get("/expenses?period=month").location == "/login?next=/expenses?period%3Dmonth"


def test_insights_match_the_users_records(user, other_user, fixed_today):
    add(user, 60, "2026-05-14", "Food")
    add(user, 100, "2026-05-02", "Shopping")
    add(user, 40, "2026-05-13", "Bills")
    add(user, 50, "2026-04-14", "Food")
    add(user, 900, "2026-04-15", "Health")  # after the same point last month
    add(other_user, 5000, "2026-05-14", "Entertainment")

    page = user.get("/insights").text
    assert "Sample data" not in page and "Entertainment" not in page
    assert hero(page) == "₹200.00"
    assert categories(page) == {"Shopping": 100, "Food": 60, "Bills": 40}
    assert shares(page) == [("Food", "30.0"), ("Bills", "20.0"), ("Shopping", "50.0")]
    assert re.search(r"<dt>Highest category</dt>\s*<dd>Shopping<small>₹100.00", page)
    assert "<dt>Transactions</dt><dd>3</dd>" in page
    # The daily and weekly charts both add up to the range's total.
    charts = page.split('<div class="columns-chart"')[1:]
    assert len(charts) == 2
    for chart in charts:
        assert sum(map(money, re.findall(r"<strong>(₹[\d,.]+)</strong>", chart))) == 200
    # 1-14 May against 1-14 April
    assert "₹150.00 more than last month (300%)" in re.sub(r"\s+", " ", page)
    assert page.count('class="entry-title"') == 3

    page = user.get("/insights?period=last-month").text
    assert hero(page) == "₹950.00" and categories(page) == {"Health": 900, "Food": 50}


@pytest.mark.parametrize("period", ["day", "yesterday", "week", "last-week", "month",
                                    "last-month", "quarter", "last-quarter", "half", "year", "all"])
def test_every_period_works_for_everyone(user, period):
    from periods import today
    add(user, 5, today().isoformat())
    for browser in (Browser(), user):
        page = browser.get(f"/insights?period={period}")
        assert page.status_code == 200
        if categories(page.text):
            assert round(sum(categories(page.text).values()), 2) == money(hero(page.text))


def test_visitors_see_labelled_samples_and_links(browser):
    page = browser.get("/insights").text
    assert "Sample data." in page and money(hero(page)) > 0
    assert 'href="/register?next=/insights"' in page
    assert 'href="/login?next=/insights"' in page
    assert hero(browser.get("/insights?period=year").text) != hero(page)


def test_new_users_and_odd_ranges(user):
    page = user.get("/insights?period=all").text
    assert "No expenses in this range" in page and hero(page) == "₹0.00"
    assert "No change from last month" in page
    for browser in (user, Browser()):
        for dates in ("from=2099-01-01&to=2099-12-31", "from=2000-01-01&to=2099-12-31",
                      "from=2001-01-01&to=2001-01-01"):
            assert browser.get("/insights?period=custom&" + dates).status_code == 200
        text = browser.get("/insights?period=custom&from=2026-02-02&to=2026-02-01").text
        assert "on or before" in text
