"""Date ranges for filters and charts. No database or Flask code here."""
from collections import namedtuple
from datetime import date, datetime, timedelta, timezone

# Spendly tracks rupees, so "today" follows Indian time wherever the server runs.
IST = timezone(timedelta(hours=5, minutes=30))

# Calendar periods: weeks start on Monday, years on 1 January.
PERIODS = {
    "day": "Today",
    "week": "This week",
    "month": "This month",
    "quarter": "This quarter",
    "half": "This half-year",
    "year": "This year",
}
MONTHS_IN = {"month": 1, "quarter": 3, "half": 6, "year": 12}

MIN_YEAR, MAX_YEAR = 2000, 2099

Bucket = namedtuple("Bucket", "label start end total")


def today():
    return datetime.now(IST).date()


def parse_date(text):
    """Return a date from YYYY-MM-DD text, or None if it isn't a usable date."""
    try:
        value = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None
    return value if MIN_YEAR <= value.year <= MAX_YEAR else None


def add_months(day, count):
    """Return the first day of the month `count` months from the given day's."""
    year, month = divmod(day.year * 12 + day.month - 1 + count, 12)
    return date(year, month + 1, 1)


def period_range(key, day):
    """Return the inclusive (start, end) of the period containing a day."""
    if key == "day":
        return day, day
    if key == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    months = MONTHS_IN[key]
    start = date(day.year, (day.month - 1) // months * months + 1, 1)
    return start, add_months(start, months) - timedelta(days=1)


def previous_to_date(key, day):
    """Return the previous period, cut at the same point as `day` is in this one.

    This compares, say, 1-10 December with 1-10 November rather than with all
    of November. A finished period is compared with the whole previous one.
    """
    start, end = period_range(key, day)
    prev_start, prev_end = period_range(key, start - timedelta(days=1))
    if day == end:
        return prev_start, prev_end
    return prev_start, min(prev_end, prev_start + (day - start))


def bucket_totals(daily, start, end):
    """Group {date: total} into chart buckets covering start to end exactly.

    Buckets are days, weeks, months or years depending on the length of the
    range. Each day falls in one bucket, so they add up to the range's total.
    """
    days = (end - start).days + 1
    if days <= 31:
        def last_day(d): return d
        def label(d): return f"{d.day} {d:%b}"
    elif days <= 100:
        def last_day(d): return period_range("week", d)[1]
        def label(d): return f"{d.day} {d:%b}"
    elif days <= 1100:
        def last_day(d): return period_range("month", d)[1]
        def label(d): return f"{d:%b}" if days <= 366 else f"{d:%b %y}"
    else:
        def last_day(d): return period_range("year", d)[1]
        def label(d): return str(d.year)

    buckets = []
    first = start
    while first <= end:
        last = min(last_day(first), end)
        total = sum(amount for day, amount in daily.items() if first <= day <= last)
        buckets.append(Bucket(label(first), first, last, total))
        first = last + timedelta(days=1)
    return buckets


def axis_ticks(highest):
    """Return evenly spaced round numbers from 0 to at least `highest`."""
    if highest <= 0:
        return [0]
    magnitude = 1
    while True:
        for step in (1, 2, 5):
            if step * magnitude * 4 >= highest:
                size = step * magnitude
                count = 1
                while size * count < highest:
                    count += 1
                return [size * i for i in range(count + 1)]
        magnitude *= 10
