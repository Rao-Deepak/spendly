# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Spendly is a personal expense tracker (amounts in rupees) built with Flask, Jinja2 templates, plain CSS and vanilla JS. It is a step-by-step course starter: much of the backend is deliberately unwritten, so check what exists before assuming a feature works.

## Commands

The virtual environment is in `venv/` (Windows layout). `python` may not be on PATH in Git Bash, so call the venv interpreter directly from the repo root:

```
venv/Scripts/python.exe app.py                              # dev server with reload, http://127.0.0.1:5001
venv/Scripts/python.exe -m pip install -r requirements.txt
venv/Scripts/python.exe -m pytest                           # all tests
venv/Scripts/python.exe -m pytest tests/test_x.py::test_y   # one test
```

pytest and pytest-flask are installed, but there are no tests yet. pytest-flask's `client` fixture needs an `app` fixture in `conftest.py`. `app.py` exposes a module-level `app`; there is no app factory. No linter or build step is configured.

## Architecture

**Routes** all live in `app.py`. `/`, `/terms` and `/privacy` only render templates. `/profile` and `/expenses/...` require login but are placeholders that return a "coming in Step N" string.

**Authentication** uses Flask sessions holding only `user_id`. `/register` and `/login` accept GET and POST, then redirect to `/dashboard`; `/logout` clears the session. A `before_request` hook sets `g.user` (a user row or `None`), which templates can also read. Put `@login_required` below `@app.route` on every page that needs a user. Emails are stored in lowercase. `SECRET_KEY` comes from the environment or a gitignored `.env` (see `.env.example`); without it the app uses a temporary key and logins end on restart. The minimum password length is 8 unless `MIN_PASSWORD_LENGTH` is set; a lower value is for local testing only.

**Database** access lives in `database/db.py` (SQLite, `expense_tracker.db`, gitignored). `get_db()` returns a connection that the caller must close; use `with closing(get_db()) as conn, conn:` for writes. `init_db()` and `seed_db()` run when `app.py` is imported.

**Templates** extend `templates/base.html`, which holds the shared navbar, footer, fonts and `style.css`/`main.js`. Its blocks are `title`, `head` (page-specific CSS), `content` and `scripts` (page-specific JS).

**Styles:**
- `static/css/style.css` is global. Use its `:root` variables for colors, fonts and radii.
- `static/css/landing.css` and `static/js/landing.js` are loaded only by `landing.html`. The landing hero has its own palette (`--hero-*`) and the Inter font, separate from the rest of the site.
- The old `.hero*` and `.mock-*` rules in `style.css` are mostly left over from the previous hero, but `.hero-badge` is still used by the terms and privacy pages.
- `terms.html` and `privacy.html` each carry their own nearly identical `.legal*` style block in `head`; change both together.

The landing page's video URL (`data-video-url` in `landing.html`) and the contact email in `privacy.html` are still placeholders.
