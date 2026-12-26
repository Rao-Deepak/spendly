"""Made-up spending that shows visitors how the insights look. Never saved."""
from datetime import timedelta

# (category, repeats every n days, first n days ago, amount)
_PATTERN = [
    ("Food", 1, 0, 180),
    ("Food", 4, 1, 320),
    ("Transport", 2, 0, 90),
    ("Bills", 30, 6, 2400),
    ("Shopping", 17, 3, 1250),
    ("Health", 23, 5, 640),
    ("Entertainment", 11, 2, 450),
    ("Other", 13, 8, 210),
]


def sample_expenses(start, end):
    """Return made-up (date, category, amount) rows from start to end."""
    return [
        # The varying part keeps the chart from looking flat.
        (end - timedelta(days=ago), category, amount + ago * 37 % 7 * amount // 10)
        for category, every, first, amount in _PATTERN
        for ago in range(first, (end - start).days + 1, every)
    ]
