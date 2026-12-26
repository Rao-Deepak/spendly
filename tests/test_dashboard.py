import random
import re
from datetime import date, timedelta

import pytest

import app as app_module
from database import db
from periods import axis_ticks, bucket_totals, parse_date, period_range, previous_to_date


def add(user, amount, day, category="Food"):
    db.create_expense(user.user_id, amount, category, day, None)


def overview(page):
    return dict(re.findall(r"<dt>([^<]+)</dt>\s*<dd>(₹[\d,.]+)</dd>\s*</div>", page))


def hero(page):
    return re.search(r'hero-number">([^<]+)<', page)[1]


# Today is Thursday, 14 May 2026. Each date sits just inside or outside a period.
BOUNDARIES = {
    "2026-05-14": 1,       # today
    "2026-05-13": 2,       # this week
    "2026-05-11": 4,       # Monday, the first day of the week
    "2026-05-10": 8,       # Sunday, last week but this month
    "2026-05-01": 16,      # first day of the month
    "2026-04-30": 32,      # last month, this quarter
    "2026-04-01": 64,      # first day of the quarter
    "2026-03-31": 128,     # last quarter, this half-year
    "2026-01-01": 256,     # first day of the half-year and the year
    "2025-12-31": 512,     # last year
}


@pytest.fixture
def spender(user, fixed_today):
    for day, amount in BOUNDARIES.items():
        add(user, amount, day)
    return user


def test_overview_totals_respect_period_boundaries(spender):
    totals = overview(spender.get("/dashboard").text)
    assert totals["Today"] == "₹1.00"
    assert totals["This week"] == "₹7.00"
    assert totals["This month"] == "₹31.00"
    assert totals["This quarter"] == "₹127.00"
    assert totals["This half-year"] == "₹511.00"
    assert totals["This year"] == "₹511.00"


@pytest.mark.parametrize("query, total, count", [
    ("", "₹31.00", 5),
    ("?period=day", "₹1.00", 1),
    ("?period=week", "₹7.00", 3),
    ("?period=yesterday", "₹2.00", 1),
    ("?period=last-week", "₹8.00", 1),
    ("?period=last-month", "₹96.00", 2),
    ("?period=last-quarter", "₹384.00", 2),
    ("?period=quarter", "₹127.00", 7),
    ("?period=half", "₹511.00", 9),
    ("?period=year", "₹511.00", 9),
    ("?period=all", "₹1,023.00", 10),
    ("?period=custom&from=2026-04-01&to=2026-04-30", "₹96.00", 2),
    ("?period=custom&from=2026-05-11&to=2026-05-11", "₹4.00", 1),
    ("?period=custom&from=2000-01-01&to=2099-12-31", "₹1,023.00", 10),
])
def test_selected_range_drives_total_chart_and_transactions(spender, query, total, count):
    page = spender.get("/dashboard" + query).text
    assert hero(page) == total
    assert f"<dt>Transactions</dt><dd>{count}</dd>" in page
    assert page.count('class="entry-title"') == min(count, 6)
    assert f"View all {count}" in page
    bars = [float(x.replace(",", "")) for x in
            re.findall(r"<strong>₹([\d,.]+)</strong>", page)]
    if bars:  # a one-day range has no trend
        assert f"{sum(bars):,.2f}" == total[1:]
    # The "View all" link shows the same expenses.
    link = re.search(r'href="([^"]+)">View all', page)[1].replace("&amp;", "&")
    assert f"{total} in total" in spender.get(link).text


def test_comparison_uses_the_same_point_in_the_previous_period(spender):
    # 1-14 May against 1-14 April, so 30 April is left out.
    page = spender.get("/dashboard").text
    assert "1 Apr 2026 – 14 Apr 2026" in page
    assert re.search(r"₹64\.00\s*<small>₹33\.00 less now", page)


def test_finished_periods_are_compared_with_the_whole_one_before(spender):
    page = spender.get("/dashboard?period=last-month").text
    assert "1 Mar 2026 – 31 Mar 2026" in page
    assert re.search(r"₹128\.00\s*<small>₹32\.00 less in this period", page)


def test_monthly_comparison_and_categories(spender):
    add(spender, 69, "2026-05-02", "Bills")
    page = spender.get("/dashboard").text
    bars = re.findall(r'hbar-label">(?:<svg.*?</svg>)?([^<]+)</span>.*?hbar-value">(₹[\d,.]+)', page, re.S)
    assert bars == [
        ("May 2026", "₹100.00"), ("Apr 2026", "₹96.00"), ("Mar 2026", "₹128.00"),
        ("Feb 2026", "₹0.00"), ("Jan 2026", "₹256.00"), ("Dec 2025", "₹512.00"),
        ("Bills", "₹69.00"), ("Food", "₹31.00"),
    ]


def test_budget(spender):
    assert "Set a budget" in spender.get("/dashboard").text
    assert spender.post("/profile/budget", monthly_budget="50").location == "/profile"
    page = spender.get("/dashboard").text
    assert "₹31.00 spent of ₹50.00" in page and "₹19.00 left" in page and "62% used" in page
    spender.post("/profile/budget", monthly_budget="25")
    assert "₹6.00 over budget" in spender.get("/dashboard").text
    for bad in ("0", "-1", "abc"):
        assert spender.post("/profile/budget", monthly_budget=bad).status_code == 400
    assert db.get_budget(spender.user_id) == 25
    spender.post("/profile/budget", monthly_budget="")
    assert db.get_budget(spender.user_id) is None


def test_empty_dashboard(user):
    for query in ("", "?period=all", "?period=day"):
        page = user.get("/dashboard" + query).text
        assert "No expenses in this range" in page and hero(page) == "₹0.00"


def test_periods_cover_the_calendar_without_gaps_or_overlaps():
    for key in ("day", "week", "month", "quarter", "half", "year"):
        day = date(2023, 12, 25)
        while day < date(2026, 3, 1):
            start, end = period_range(key, day)
            assert start <= day <= end
            assert period_range(key, end + timedelta(days=1))[0] == end + timedelta(days=1)
            prev_start, prev_end = previous_to_date(key, day)
            assert prev_start <= prev_end < start
            day += timedelta(days=1)


def test_previous_period_edges():
    assert previous_to_date("month", date(2026, 3, 30)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert previous_to_date("month", date(2026, 2, 28)) == (date(2026, 1, 1), date(2026, 1, 31))
    assert previous_to_date("month", date(2024, 2, 28)) == (date(2024, 1, 1), date(2024, 1, 28))


def test_buckets_never_lose_or_double_count_a_day():
    rng = random.Random(1)
    for length in (1, 7, 31, 32, 92, 100, 101, 184, 366, 367, 1100, 1101, 5000):
        start = date(2020, 1, 1) + timedelta(days=rng.randrange(400))
        end = start + timedelta(days=length - 1)
        daily = {start + timedelta(days=i): 1 for i in range(length)}
        buckets = bucket_totals(daily, start, end)
        assert buckets[0].start == start and buckets[-1].end == end
        assert all(b.start == a.end + timedelta(days=1) for a, b in zip(buckets, buckets[1:]))
        assert sum(b.total for b in buckets) == length
        assert len(buckets) <= 38  # 1100 days can touch 38 months


def test_parse_date():
    assert parse_date("2024-02-29") == date(2024, 2, 29)
    for bad in ("", "2025-02-29", "29-02-2024", "1999-12-31", "2100-01-01", "20240101"):
        assert parse_date(bad) is None


def test_axis_ticks_and_money():
    for value in (0.5, 1, 99, 100, 101, 5533.5, 1e7):
        ticks = axis_ticks(value)
        assert ticks[0] == 0 and ticks[-1] >= value and 2 <= len(ticks) <= 5
    assert app_module.inr(0) == "₹0.00"
    assert app_module.inr(999) == "₹999.00"
    assert app_module.inr(1234567.5) == "₹12,34,567.50"
    assert app_module.inr(-150000) == "-₹1,50,000.00"
    assert app_module.inr_short(150000) == "₹1.5L"
