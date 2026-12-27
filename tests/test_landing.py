import re
from datetime import date

from database import db
from samples import sample_expenses


def section(page, name):
    return re.search(rf'<section class="panel" id="{name}".*?</section>', page.text, re.S)[0]


def facts(html):
    return dict(re.findall(r"<dt>([^<]+)</dt><dd>([^<]+)</dd>", html))


def test_each_feature_link_has_a_section(browser):
    page = browser.get("/")
    for name in ("track", "insights", "budget"):
        assert f'<a href="#{name}">' in page.text
        assert 'href="#features"' in section(page, name)  # the Close button
    for category in db.CATEGORIES:
        assert f'value="{category}"' in section(page, "track")


def test_visitors_get_samples_and_sign_in_links(browser):
    page = browser.get("/")
    for name in ("track", "insights", "budget"):
        html = section(page, name)
        assert 'href="/login"' in html and 'href="/register"' in html
        assert "/dashboard" not in html and "/expenses" not in html
    assert "Sample data" in section(page, "insights")
    assert "Sample data" in section(page, "budget")
    assert "<form" not in section(page, "budget")


def test_insights_use_only_the_users_own_expenses(user, other_user, fixed_today):
    for day, amount in {
        "2026-05-14": 1, "2026-05-13": 2, "2026-05-11": 4, "2026-05-10": 8,
        "2026-05-04": 16, "2026-04-30": 32, "2025-12-01": 64, "2025-11-30": 128,
    }.items():
        db.create_expense(user.user_id, amount, "Food", day, None)
    db.create_expense(other_user.user_id, 5000, "Health", "2026-05-14", "Private")

    html = section(user.get("/"), "insights")
    assert facts(html) == {
        "Today": "₹1.00", "Yesterday": "₹2.00", "Last 14 days": "₹31.00",
        "This week": "₹7.00", "Last week": "₹24.00", "Last 8 weeks": "₹63.00",
        "This month": "₹31.00", "Last month": "₹32.00", "Last 6 months": "₹127.00",
    }
    assert "Sample data" not in html and "Health" not in html
    assert 'href="/dashboard"' in html


def test_new_users_see_no_sample_figures(user):
    page = user.get("/")
    assert "No expenses in the last six months" in section(page, "insights")
    assert "Sample data" not in page.text
    assert 'href="/expenses/add"' in section(page, "track")


def test_budget_is_saved_from_the_landing_page(user, other_user, fixed_today):
    db.create_expense(user.user_id, 79, "Food", "2026-05-01", None)
    db.create_expense(user.user_id, 500, "Food", "2026-04-30", None)  # not this month

    response = user.post("/profile/budget", monthly_budget="100", page="landing")
    assert response.location == "/#budget"
    html = section(user.get("/"), "budget")
    assert facts(html) == {
        "Monthly budget": "₹100.00", "Spent so far": "₹79.00", "Remaining": "₹21.00"}
    assert "budget-status--ok" in html and 'value="100.00"' in html

    db.create_expense(user.user_id, 1, "Food", "2026-05-02", None)
    assert "Only ₹20.00 left" in section(user.get("/"), "budget")
    db.create_expense(user.user_id, 25, "Food", "2026-05-02", None)
    html = section(user.get("/"), "budget")
    assert "₹5.00 over budget" in html and facts(html)["Remaining"] == "-₹5.00"

    # Another account neither sees nor changes it.
    assert "₹100.00" not in other_user.get("/").text
    other_user.post("/profile/budget", monthly_budget="900", page="landing")
    assert db.get_budget(user.user_id) == 100
    assert db.get_budget(other_user.user_id) == 900


def test_bad_budgets_are_explained_on_the_landing_page(user):
    response = user.post("/profile/budget", monthly_budget="-5", page="landing")
    assert response.status_code == 400
    html = section(response, "budget")
    assert "Amount must be more than zero." in html and 'value="-5"' in html
    assert db.get_budget(user.user_id) is None


def test_visitors_cannot_set_a_budget(browser):
    response = browser.post("/profile/budget", monthly_budget="100", page="landing")
    assert response.location == "/login"


def test_samples_stay_inside_the_range():
    start, end = date(2025, 12, 1), date(2026, 5, 14)
    rows = sample_expenses(start, end)
    assert {category for _, category, _ in rows} == set(db.CATEGORIES)
    assert all(start <= day <= end and amount > 0 for day, _, amount in rows)


def test_video_is_the_local_walkthrough(browser):
    response = browser.get("/")
    dialog = re.search(r'<dialog class="video-modal".*?</dialog>', response.text, re.S)[0]
    assert "controls" in dialog and 'id="video-close"' in dialog
    assert "youtube" not in response.text + response.headers["Content-Security-Policy"]
    video = re.search(r'<source src="([^"]+)" type="video/mp4"', dialog)[1]
    # Browsers ask for parts of the file, and iPhones play nothing without them.
    part = browser.client.get(video, headers={"Range": "bytes=4-7"})
    assert (part.status_code, part.data, part.mimetype) == (206, b"ftyp", "video/mp4")
    assert browser.get(re.search(r'poster="([^"]+)"', dialog)[1]).status_code == 200
