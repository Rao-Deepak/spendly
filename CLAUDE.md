# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Spendly is a personal expense tracker (amounts in rupees) built with Flask, Jinja2 templates, plain CSS and vanilla JS. Users register, record expenses, and see totals, charts and a monthly budget. Feature specs are in `.claude/specs/`.

## Commands

The virtual environment is in `venv/` (Windows layout). `python` may not be on PATH in Git Bash, so call the venv interpreter directly from the repo root:

```
venv/Scripts/python.exe app.py                              # dev server with reload, http://127.0.0.1:5001
venv/Scripts/python.exe -m pip install -r requirements.txt
venv/Scripts/python.exe -m pytest                           # all tests
venv/Scripts/python.exe -m pytest tests/test_x.py::test_y   # one test
```

Tests live in `tests/`. `conftest.py` points `database.db.DB_PATH` at a temporary file and sets the environment **before** importing `app`, so tests never touch `expense_tracker.db`; keep that order. Its `Browser` helper adds the CSRF token to every POST. `app.py` exposes a module-level `app`; there is no app factory. No linter or build step is configured.

## Architecture

**Routes** all live in `app.py`. Public: `/`, `/terms`, `/privacy`, `/register`, `/login`. Login required: `/dashboard`, `/expenses` (search, filter, sort, 20 per page), `/expenses/add`, `/expenses/<id>/edit`, `/expenses/<id>/delete` (GET asks, POST deletes), `/profile` and its POST-only `/profile/name`, `/profile/password`, `/profile/budget`. `/logout` is POST only. Someone else's expense returns 404. HTTP errors render `error.html`.

**Authentication** uses Flask sessions. A `before_request` hook sets `g.user` (a user row or `None`), which templates can also read. Put `@login_required` below `@app.route` on every page that needs a user. The session also holds a fingerprint of the password hash, so changing the password ends other sessions. Emails are stored in lowercase. Five failed logins for one email and IP address block it for 15 minutes.

**CSRF:** every POST is checked. Put `{{ csrf_field() }}` from `_macros.html` in every POST form.

**Configuration** comes from the environment or a gitignored `.env`; `.env.example` lists every variable. `APP_ENV=production` requires `SECRET_KEY`, turns on secure cookies, enforces the 8-character minimum password and skips the demo data. A lower `MIN_PASSWORD_LENGTH` is for local testing only.

**Dates:** `periods.py` holds all period logic. Use its `today()` (Indian time), not `date.today()`. Weeks start on Monday; quarters, half-years and years follow the calendar.

**Database** access lives in `database/db.py` (SQLite, `expense_tracker.db`, gitignored). `get_db()` returns a connection that the caller must close; use `with closing(get_db()) as conn, conn:` for writes. Every expense helper takes `user_id` and filters by it. `init_db()` and `seed_db()` run when `app.py` is imported. Back the database up to `backups/` (gitignored) before changing its schema.

**Templates** extend `templates/base.html`, which holds the shared navbar, footer, flash messages, fonts and `style.css`/`main.js`. Its blocks are `title`, `head` (page-specific CSS), `content` and `scripts` (page-specific JS). `_macros.html` has the shared icons, alerts, CSRF field and expense summary. The `inr`, `inr_short` and `nice_date` filters format money and dates.

**Styles:**
- `static/css/style.css` is global. Its `:root` variables use `light-dark()`; use them for every color so both themes work.
- The theme is a `theme` cookie that the server writes into `<html data-theme>`. Without it, the page follows the device.
- `dashboard.css`, `expenses.css` and `landing.css` are loaded only by the pages that need them. The landing hero has its own palette (`--hero-*`) and the Inter font.
- Charts are HTML and CSS bars rendered by the server; there is no chart library.

The landing page's video URL (`data-video-url` in `landing.html`) is still a placeholder, and the privacy page shows a contact email only when `CONTACT_EMAIL` is set.
