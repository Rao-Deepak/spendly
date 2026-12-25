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

**Routes** all live in `app.py`. The page routes (`/`, `/register`, `/login`, `/terms`, `/privacy`) only render templates. `/logout`, `/profile` and `/expenses/...` are placeholders that return a "coming in Step N" string.

**Not implemented yet:**
- `database/db.py` contains only comments specifying `get_db()` (SQLite connection with row factory and foreign keys enabled), `init_db()` (`CREATE TABLE IF NOT EXISTS`) and `seed_db()`. The database file is expected to be `expense_tracker.db`, which is gitignored.
- The login and register forms already POST and their templates display an `error` variable, but both routes accept GET only, so submitting returns 405. There are no sessions, and no `secret_key` is set.

**Templates** extend `templates/base.html`, which holds the shared navbar, footer, fonts and `style.css`/`main.js`. Its blocks are `title`, `head` (page-specific CSS), `content` and `scripts` (page-specific JS).

**Styles:**
- `static/css/style.css` is global. Use its `:root` variables for colors, fonts and radii.
- `static/css/landing.css` and `static/js/landing.js` are loaded only by `landing.html`. The landing hero has its own palette (`--hero-*`) and the Inter font, separate from the rest of the site.
- The old `.hero*` and `.mock-*` rules in `style.css` are mostly left over from the previous hero, but `.hero-badge` is still used by the terms and privacy pages.
- `terms.html` and `privacy.html` each carry their own nearly identical `.legal*` style block in `head`; change both together.

The landing page's video URL (`data-video-url` in `landing.html`) and the contact email in `privacy.html` are still placeholders.
