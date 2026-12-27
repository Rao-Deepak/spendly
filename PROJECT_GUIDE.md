# Spendly Project Guide

The reference document for the Spendly project: what it is, how it works, what is finished and what comes next. It describes the code as it was on **27 December 2026**. If the code and this guide disagree, trust the code and correct the guide.

`CLAUDE.md` is the short companion file with day-to-day coding rules.

**Contents**

1. [Project overview](#1-project-overview)
2. [Project structure](#2-project-structure)
3. [Architecture and request flow](#3-architecture-and-request-flow)
4. [Database](#4-database)
5. [Features](#5-features)
6. [Routes and navigation](#6-routes-and-navigation)
7. [Frontend and UI](#7-frontend-and-ui)
8. [Setup and running (Windows PowerShell)](#8-setup-and-running-windows-powershell)
9. [Git and GitHub workflow](#9-git-and-github-workflow)
10. [Development history and decisions](#10-development-history-and-decisions)
11. [Current status and roadmap](#11-current-status-and-roadmap)
12. [How Future AI Assistants Should Work on Spendly](#12-how-future-ai-assistants-should-work-on-spendly)
13. [Maintaining this guide](#13-maintaining-this-guide)

---

## 1. Project overview

**Spendly** is a personal expense tracker for the web, with all amounts in Indian rupees (₹). People register, record what they spend, and see where the money goes through totals, charts, date filters and a monthly budget.

| | |
|---|---|
| **Problem it solves** | Everyday spending is easy to lose track of. Spendly makes recording it quick and shows the patterns. |
| **Objectives** | Fast entry, accurate totals, clear insights, and strict privacy between accounts |
| **Target users** | Individuals in India tracking their own spending. There are no shared or business accounts. |
| **Core functionality** | Accounts, expense management, search and filters, dashboard, insights, monthly budget |

### Technology

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| Web framework | Flask 3.1.3 with Werkzeug 3.1.6 |
| Templates | Jinja2 (comes with Flask) |
| Database | SQLite, through Python's built-in `sqlite3`. No ORM. |
| Frontend | HTML, plain CSS and vanilla JavaScript. No framework, chart library or build step. |
| Configuration | `python-dotenv` 1.2.4 |
| Tests | `pytest` 8.3.5. `pytest-flask` 1.3.0 is installed, but the tests don't use its features directly. |
| External services | Google Fonts on every page |

### Status at a glance

- The core application works, and 139 automated tests pass.
- It runs as a **local development app**. It has not been deployed, and some deployment pieces are missing (section 11B).
- The complete app is on the branch `feature/complete-app`, **not yet merged into `main`** (section 9).

---

## 2. Project structure

```text
expense-tracker/            <- project root (inside an outer folder that is also named expense-tracker)
├── app.py                  Routes, sessions, validation and page logic
├── periods.py              Date ranges and chart grouping
├── samples.py              Made-up spending shown to visitors
├── database/
│   ├── __init__.py         Empty; makes the folder a package
│   └── db.py               Schema and every SQL query
├── templates/              Jinja2 pages and shared pieces
├── static/
│   ├── css/                style, dashboard, expenses and landing styles
│   ├── js/                 main.js and landing.js
│   ├── video/              Walkthrough video and its cover image
│   └── favicon.svg
├── tests/                  Automated tests
├── .claude/
│   ├── specs/              Feature specifications
│   ├── plans/              Implementation plans (local only, not in Git)
│   └── commands/           Claude Code slash commands
├── backups/                Database copies (local only, not in Git)
├── expense_tracker.db      The database (local only, not in Git)
├── .env                    Secrets and settings (local only, not in Git)
├── .env.example            Lists every setting, without secrets
├── requirements.txt        Pinned dependencies
├── CLAUDE.md               Coding rules for Claude Code
└── PROJECT_GUIDE.md        This file
```

### Python files

| File | What it does and why it exists | Used by | Depends on |
|---|---|---|---|
| `app.py` | Creates the module-level Flask `app`; holds all routes, authentication, CSRF checks, form validation, template filters and the calculations behind each page | The server and the tests | `database/db.py`, `periods.py`, `samples.py`, Flask |
| `periods.py` | All date logic: what "today", "last month" or "this quarter" means, comparison dates, chart buckets and axis ticks. Kept free of Flask and SQL so it is easy to test. | `app.py`, tests | Standard library only |
| `samples.py` | `sample_expenses()` generates made-up spending so visitors can see how insights look. Never saved to the database. | `app.py` | Standard library only |
| `database/db.py` | Opens connections, creates the schema and holds **every** SQL query | `app.py`, tests | `sqlite3`, Werkzeug password hashing |

### Templates

| File | Purpose |
|---|---|
| `base.html` | Shared layout: head, navbar, notifications, footer, scripts |
| `_macros.html` | Reusable pieces (section 7). Never rendered on its own. |
| `landing.html` | Home page: hero, three feature cards, call to action, video dialog |
| `_landing_board.html` | The finance board in the hero |
| `_landing_features.html` | The Track, Insights and Budget sections opened from the hero's three links |
| `register.html`, `login.html` | Account forms |
| `dashboard.html` | Overview totals, budget, and spending for a chosen period |
| `insights.html` | Detailed analytics, or labelled samples for visitors |
| `expenses.html` | Expense list with filters, chart and category breakdown |
| `expense_form.html` | Shared by Add and Edit |
| `expense_delete.html` | Delete confirmation |
| `profile.html` | Account facts, name, budget and password forms |
| `error.html` | Every HTTP error |
| `terms.html`, `privacy.html` | Legal pages |

### CSS and JavaScript

| File | Loaded by | Contents |
|---|---|---|
| `static/css/style.css` | Every page | Color variables, layout, navbar, cards, buttons, forms, notifications |
| `static/css/dashboard.css` | Dashboard, insights, expenses, landing | Charts, date filter, budget meter, category colors |
| `static/css/expenses.css` | Expenses | Filter form, table, pagination |
| `static/css/landing.css` | Landing | Hero, finance board, feature sections, video dialog |
| `static/js/main.js` | Every page | Theme, mobile menu, notifications, loading buttons, custom-date limits |
| `static/js/landing.js` | Landing | Video dialog and the practice expense list |

### Specifications and commands

| File | Notes |
|---|---|
| `.claude/specs/01-database-setup.md` | The original `users` and `expenses` tables and demo data |
| `.claude/specs/02-registration.md` | **Partly superseded.** The note at its top lists what changed. |
| `.claude/specs/03-login-security.md` | CSRF, login attempt limit, POST-only logout |
| `.claude/commands/create-spec.md` | `/create-spec`: starts a feature branch and spec from `main` |
| `.claude/commands/seed-user.md`, `seed-expense.md` | Add dummy data to the **real** local database. Use with care (section 11B). |

The checkboxes in the specs were never ticked, so they don't show what is done. Use section 11 instead. Later features (dashboard, expenses, budgets, insights, the finance board) have no spec file.

---

## 3. Architecture and request flow

Spendly is a server-rendered application. The browser sends an ordinary link or form request, Flask does the work, and a complete HTML page comes back. There is no JSON API, and JavaScript only adds conveniences.

```mermaid
flowchart LR
    B[Browser<br/>HTML, CSS, JS] -->|GET or POST| H[Request hooks<br/>load user, check CSRF]
    H --> R[Route in app.py]
    R --> L[Business logic<br/>app.py, periods.py]
    L --> D[Helpers in database/db.py]
    D --> S[(expense_tracker.db)]
    S --> D --> L
    L --> T[Jinja2 template]
    T -->|HTML and security headers| B
    X[samples.py] -.->|visitors only| L
```

### What happens on every request

1. `load_current_user()` sets `g.user` to the signed-in user's row, or `None`. It ends the session if the password has changed since sign-in.
2. `check_csrf_token()` rejects any POST that lacks this session's token.
3. `@login_required` sends visitors to `/login?next=<page>` on private pages.
4. The route validates input, calls database helpers, and renders a template or redirects.
5. `add_security_headers()` adds a Content Security Policy and related headers. Pages for signed-in users are marked `no-store`, so the browser doesn't cache them.

### Example: adding an expense

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as add_expense()
    participant V as read_expense_form()
    participant D as db.create_expense()
    U->>F: POST /expenses/add with CSRF token
    F->>V: Validate title, amount, category, date, description
    alt Something is invalid
        V-->>F: errors
        F-->>U: 400, same form with messages and typed values
    else Valid
        F->>D: Insert with the signed-in user's id
        F-->>U: Redirect to /expenses with a notification
        U->>F: GET /expenses shows updated list, totals and charts
    end
```

Redirecting after a successful POST means reloading the page can't submit it twice. Nothing is cached on the server, so every page reflects the latest records.

### Key functions in `app.py`

| Function | Role |
|---|---|
| `next_path()` | Returns the page to open after signing in. Accepts only paths on this site. |
| `log_in()` | Clears the session and starts a new one |
| `parse_amount()`, `read_expense_form()` | Validate money and expense forms |
| `read_date_range()` | Turns `period`, `from` and `to` in the address into dates |
| `spending()` | Daily and category totals for a range, from the database for users or from samples for visitors |
| `month_board()` | Figures for the landing page board |
| `spending_insights()` | Daily, weekly and monthly views in the landing page's Insights section |
| `chart()`, `doughnut()` | Prepare chart data for the templates |

---

## 4. Database

| | |
|---|---|
| **File** | `expense_tracker.db` in the project root (`DB_PATH` in `database/db.py`) |
| **Engine** | SQLite, one file, no server |
| **Foreign keys** | Switched on for every connection by `get_db()` |

### Relationships

```mermaid
erDiagram
    users ||--o{ expenses : "records"
    users ||--o| budgets : "sets"
    users {
        INTEGER id PK
        TEXT name
        TEXT email UK
        TEXT password_hash
        TEXT created_at
    }
    expenses {
        INTEGER id PK
        INTEGER user_id FK
        REAL amount
        TEXT category
        TEXT date
        TEXT description
        TEXT created_at
        TEXT title
    }
    budgets {
        INTEGER user_id PK, FK
        REAL monthly_amount
    }
    login_attempts {
        INTEGER id PK
        TEXT email
        TEXT ip_address
        TEXT attempted_at
    }
```

- One user has many expenses, and at most one budget.
- `login_attempts` has **no foreign key on purpose**. It also records attempts for emails that have no account, so the login limit doesn't reveal who is registered.

### Tables

**`users`**

| Column | Type | Rules |
|---|---|---|
| `id` | INTEGER | Primary key, autoincrement |
| `name` | TEXT | Required |
| `email` | TEXT | Required, unique, stored in lowercase |
| `password_hash` | TEXT | Required. The password itself is never stored. |
| `created_at` | TEXT | Defaults to the current UTC time |

**`expenses`**

| Column | Type | Rules |
|---|---|---|
| `id` | INTEGER | Primary key, autoincrement |
| `user_id` | INTEGER | Required, references `users.id` |
| `amount` | REAL | Required. The app allows 0.01 to 9,99,99,999.99. |
| `category` | TEXT | Required. The app allows only `db.CATEGORIES`. |
| `date` | TEXT | Required, `YYYY-MM-DD` |
| `description` | TEXT | Optional, up to 200 characters |
| `created_at` | TEXT | Defaults to the current UTC time |
| `title` | TEXT | Required by the form, up to 100 characters. NULL for expenses recorded before titles existed. |

**`budgets`**

| Column | Type | Rules |
|---|---|---|
| `user_id` | INTEGER | Primary key, references `users.id` |
| `monthly_amount` | REAL | Required, must be more than 0 |

**`login_attempts`** (failed logins only)

| Column | Type | Rules |
|---|---|---|
| `id` | INTEGER | Primary key, autoincrement |
| `email` | TEXT | Required, lowercase |
| `ip_address` | TEXT | Required |
| `attempted_at` | TEXT | Required, defaults to the current UTC time |

SQLite also keeps an internal `sqlite_sequence` table for autoincrement. Leave it alone.

### Indexes and constraints

| Name | Covers | Why |
|---|---|---|
| Automatic unique index | `users.email` | Prevents duplicate accounts, even with simultaneous sign-ups |
| `idx_expenses_user_date` | `expenses (user_id, date)` | Speeds up one user's date ranges |
| `idx_login_attempts_lookup` | `login_attempts (email, ip_address, attempted_at)` | Speeds up the login limit |

Lengths, categories, amounts and future dates are checked in `app.py`, not by the database. Foreign keys have no cascade: a user who has expenses or a budget can't be deleted until those rows are.

### Initialization

Importing `app.py` runs both of these, so starting the app is enough:

- `init_db()` creates any missing tables and indexes, and is safe to repeat.
- `seed_db()` adds one demo user with eight expenses, **only if there are no users and `APP_ENV` is not `production`**. The demo sign-in details are in that function.

### Migrations

There is no migration tool. Small changes are made in `init_db()`:

- **New table or index:** use `CREATE ... IF NOT EXISTS`.
- **New column:** add it to the `CREATE TABLE` statement, and add an `ALTER TABLE` that runs only if `PRAGMA table_info` shows the column is missing. `title` is the working example.

**Always back up to `backups/` first.** The development server reloads when a file is saved, so it applies a schema change to the real database as soon as you save `db.py`. Stop the server before editing the schema.

### Data operations

All SQL is in `database/db.py` and passes values as parameters.

| Operation | Users | Expenses | Budgets | Login attempts |
|---|---|---|---|---|
| **Insert** | `create_user` | `create_expense` | `set_budget` | `record_failed_login` |
| **Read** | `get_user_by_email`, `get_user_by_id` | `get_expenses`, `get_expense`, `summarize_expenses`, `get_category_totals`, `get_daily_totals` | `get_budget` | `count_failed_logins` |
| **Update** | `update_user_name`, `update_user_password` | `update_expense` | `set_budget` | None |
| **Delete** | None | `delete_expense` | `set_budget` with `None` | `clear_failed_logins`; old rows also go when a new failure is recorded |

Every expense and budget helper requires a `user_id` and filters by it. This keeps accounts separate, so never add a query that skips it.

---

## 5. Features

**Status** describes the code. The **Tested** column names the automated test file; section 11A also lists what was checked in a real browser.

### Accounts and security

| Feature | How it works | Access and route | Template | Tables | Status | Tested |
|---|---|---|---|---|---|---|
| **Registration** | Name, email, password and confirmation. Signs the user in afterwards. Duplicate emails get a 409 message. | "Get started", `/register` | `register.html` | `users` | Working | `test_auth.py` |
| **Login** | Email and password. Returns people to the private page they wanted. | "Sign in", `/login` | `login.html` | `users`, `login_attempts` | Working | `test_auth.py` |
| **Logout** | A POST form, so another site can't trigger it | "Sign out", `/logout` | None | None | Working | `test_auth.py` |
| **Sessions** | Flask's signed cookie, which ends when the browser closes. Changing the password ends all other sessions. | Automatic | None | `users` | Working | `test_auth.py` |
| **Login security** | Five failures for one email and IP address block further tries for 15 minutes. Also CSRF tokens, hashed passwords and security headers. | Automatic | `login.html`, `error.html` | `login_attempts` | Working | `test_auth.py` |
| **User profile** | Shows account facts; changes name, budget and password. The email can't be changed. | "Profile", `/profile` | `profile.html` | `users`, `budgets`, `expenses` | Working | `test_auth.py`, `test_dashboard.py` |

### Expenses

| Feature | How it works | Access and route | Template | Tables | Status | Tested |
|---|---|---|---|---|---|---|
| **Add** | Title, amount, category, date and optional description. Future dates are refused. | "Add expense", `/expenses/add` | `expense_form.html` | `expenses` | Working | `test_expenses.py` |
| **Edit** | Same form, filled in | Pencil icon, `/expenses/<id>/edit` | `expense_form.html` | `expenses` | Working | `test_expenses.py` |
| **Delete** | Asks first; only the POST deletes. It can't be undone. | Bin icon, `/expenses/<id>/delete` | `expense_delete.html` | `expenses` | Working | `test_expenses.py` |
| **List and sorting** | 20 per page; newest, oldest, highest or lowest first | "Expenses", `/expenses` | `expenses.html` | `expenses` | Working | `test_expenses.py` |
| **Search** | Looks in title, description and category | Search box, `?q=` | `expenses.html` | `expenses` | Working | `test_expenses.py` |
| **Category filter** | One category at a time | Drop-down, `?category=` | `expenses.html` | `expenses` | Working | `test_expenses.py` |
| **Date filters** | See the periods below. Search, category and sorting are kept. | Date links, `?period=` | `expenses.html`, `dashboard.html`, `insights.html` | `expenses` | Working | `test_expenses.py`, `test_dashboard.py`, `test_insights.py` |
| **Custom date range** | Start and end dates. A start after the end is refused in the browser and on the server. | Date form, `?period=custom&from=&to=` | Same three | `expenses` | Working | Same three |

The categories are fixed: Food, Transport, Bills, Health, Entertainment, Shopping and Other. Users can't add their own.

### Summaries, analytics and budget

| Feature | How it works | Access and route | Template | Tables | Status | Tested |
|---|---|---|---|---|---|---|
| **Dashboard** | Six current-period totals, six-month comparison, budget, and a section for any chosen period | "Dashboard", `/dashboard` | `dashboard.html` | `expenses`, `budgets` | Working | `test_dashboard.py` |
| **Period summaries** | Daily, weekly, monthly, quarterly, half-yearly and yearly totals | Top of the dashboard | `dashboard.html` | `expenses` | Working | `test_dashboard.py` |
| **Spending analytics** | Highest category, doughnut and bar charts, daily and weekly trends, recent transactions, month comparison | "Insights", `/insights` | `insights.html` | `expenses` | Working | `test_insights.py` |
| **Monthly budget** | One amount for every month. Shows what is left, warns from 80%, and shows overspending. | `/profile`, `/#budget`; saved by `/profile/budget` | `profile.html`, `dashboard.html`, `_landing_features.html` | `budgets`, `expenses` | Working | `test_dashboard.py`, `test_landing.py` |

**Periods offered:** Today, Yesterday, This week, Last week, This month, Last month, This quarter, Last quarter, This half-year, This year, All time and custom dates. Weeks start on Monday, and "today" always follows Indian time.

**How figures are calculated**

- *Category share* = category total ÷ range total × 100.
- *Change from last month* = (this month − last month) ÷ last month × 100. While a month is in progress, last month is **counted only up to the same day**, because comparing 10 days with 30 would mislead. A finished month is compared with the whole month before.
- With nothing spent in the earlier period, no percentage is shown.
- The insights page's daily chart covers at most the latest 31 days of the range, and its weekly chart the latest 26 weeks.

### Landing page and appearance

| Feature | How it works | Access and route | Template | Tables | Status | Tested |
|---|---|---|---|---|---|---|
| **Feature cards** | Three cards linking to `/expenses/add`, `/insights` and `/expenses?period=month` | Below the hero on `/` | `landing.html` | None | Working | `test_insights.py` |
| **Finance board** | Signed-in users see their own month. Visitors see "Dashboard Preview · Sample data". | Hero on `/` | `_landing_board.html` | `expenses` | Working | `test_landing_board.py` |
| **Hero sections** | Track, Insights and Budget sections | `/#track`, `/#insights`, `/#budget` | `_landing_features.html` | `expenses`, `budgets` | Working | `test_landing.py` |
| **Practice list** | Try adding, editing and deleting. Lives only in the page and saves nothing. | Inside `/#track` | `_landing_features.html` | None | Working by design; **its JavaScript has no automated test** | Markup only, `test_landing.py` |
| **"See how it works" video** | Plays an 83-second captioned walkthrough of the real app, with made-up data, in a dialog | Hero on `/` | `landing.html` | None | Working | Page and file in `test_landing.py`; playback checked in Edge |
| **Light and dark mode** | Follows the device until the user picks one; remembered in a cookie | Sun/moon button | `base.html` | None | Working | Cookie handling in `test_auth.py`; the button itself isn't automated |

---

## 6. Routes and navigation

All routes are in `app.py`. "User" means signing in is required.

| Method | URL | Function | Purpose | Access | Template | Database work |
|---|---|---|---|---|---|---|
| GET | `/` | `landing` | Home page | Public | `landing.html` | None for visitors; the user's totals and budget |
| GET | `/insights` | `insights` | Spending analytics | Public | `insights.html` | None for visitors; the user's expenses |
| GET | `/terms` | `terms` | Terms and conditions | Public | `terms.html` | None |
| GET | `/privacy` | `privacy` | Privacy policy | Public | `privacy.html` | None |
| GET, POST | `/register` | `register` | Create an account | Public | `register.html` | Insert a user |
| GET, POST | `/login` | `login` | Sign in | Public | `login.html` | Read a user; count, add or clear failed logins |
| POST | `/logout` | `logout` | Sign out | Public (harmless if signed out) | Redirect | None |
| GET | `/dashboard` | `dashboard` | Overview and period details | User | `dashboard.html` | Read expenses and budget |
| GET | `/expenses` | `expenses` | List, search, filter and sort | User | `expenses.html` | Read expenses |
| GET, POST | `/expenses/add` | `add_expense` | Add an expense | User | `expense_form.html` | Insert an expense |
| GET, POST | `/expenses/<int:id>/edit` | `edit_expense` | Edit an expense | User, owner only | `expense_form.html` | Read and update an expense |
| GET, POST | `/expenses/<int:id>/delete` | `delete_expense` | Confirm, then delete | User, owner only | `expense_delete.html` | Read and delete an expense |
| GET | `/profile` | `profile` | Account page | User | `profile.html` | Read totals and budget |
| POST | `/profile/name` | `update_name` | Change name | User | Redirect, or `profile.html` with an error | Update the user |
| POST | `/profile/password` | `update_password` | Change password | User | Redirect, or `profile.html` with an error | Update the user |
| POST | `/profile/budget` | `update_budget` | Set or remove the budget | User | Redirect, or the form's page with an error | Insert, update or delete a budget |

Flask also serves `/static/<path:filename>`. On signed-in requests, every page also reads the user's row.

**Query parameters**

| Page | Parameters |
|---|---|
| `/dashboard`, `/insights` | `period`, `from`, `to` |
| `/expenses` | `period`, `from`, `to`, `q`, `category`, `sort`, `page` |
| `/login`, `/register` | `next` |

`period` is one of `day`, `yesterday`, `week`, `last-week`, `month`, `last-month`, `quarter`, `last-quarter`, `half`, `year`, `all` or `custom`. Unknown values fall back to the page's default.

**Error responses:** 400 for an invalid form or CSRF token, 401 for a wrong password, 404 for an unknown page or someone else's expense, 405 for a wrong method, 409 for an email already registered, 413 for a request over 64 KB, and 429 while login is blocked.

### Navigation

```mermaid
flowchart TD
    L["Landing /"] --> R[Register]
    L --> S[Login]
    L --> I[Insights]
    L -->|private page while signed out| S
    S -->|back to the wanted page, or| D[Dashboard]
    R -->|back to the wanted page, or| D
    D --> E[Expenses]
    D --> I
    D --> P[Profile]
    E --> A[Add]
    E --> C[Edit]
    E --> X[Delete]
    A --> E
    C --> E
    X --> E
    D -->|Sign out| S
```

Signed-in users have Dashboard, Expenses, Insights, Profile, Add expense and Sign out in the navbar on every page. Visitors have Sign in and Get started.

---

## 7. Frontend and UI

### Template inheritance

Every page extends `base.html` and fills in its blocks:

| Block | Use |
|---|---|
| `title` | Browser tab title, written as `Page — Spendly` |
| `head` | Extra stylesheets for this page |
| `content` | The page |
| `scripts` | Extra JavaScript for this page |

### Reusable pieces in `_macros.html`

| Macro | Draws |
|---|---|
| `icon(name)` | A line icon, including one for each category |
| `csrf_field()` | The hidden token. **Every POST form needs it.** |
| `alert(message, kind)` | An error or success box |
| `expense_name(expense)`, `expense_summary(expense, meta)` | An expense's name, or its icon, name and details |
| `date_range(start, end)` | A date range as text |
| `date_filter(endpoint, periods, selected, keep, anchor)` | Period links and the custom date form |
| `column_chart(trend)` | Vertical bars with a "Show as a table" option |
| `category_bars(categories, total)`, `month_bars(months)` | Horizontal bars |
| `doughnut_ring(slices)`, `doughnut_chart(data)` | The ring alone, or with a legend |
| `budget_meter(budget, spent)` | The budget bar and its warning |

Template filters: `inr` (₹12,34,567.50), `inr_short` (₹1.5L, for chart axes only) and `nice_date` (5 Dec 2026).

### Charts

The server draws all charts as HTML, CSS and SVG, so they work without JavaScript. To add one, prepare its data with `chart()` or `doughnut()` and use the matching macro.

Each category has a **fixed color** set by its position in `db.CATEGORIES` (`--series-1` to `--series-7` in `dashboard.css`). The set and its order were checked for color-blind readers in both themes. Reordering categories or changing a color breaks that check.

### JavaScript

`main.js` handles:

- the theme button and the mobile menu (Escape closes it)
- dismissing notifications
- a loading state that prevents double submission
- stopping an end date before the start date
- resetting unapplied filters after the Back button

`landing.js` handles the video dialog and the practice list. The practice list repeats the amount rules from `parse_amount()`, so change both together.

### Themes

`style.css` defines every color once with `light-dark(light, dark)`. The page follows the device unless the `theme` cookie is set; the server then writes `data-theme` into the `<html>` tag, so there is no flash of the wrong theme.

### Responsive layout

| Width | What changes |
|---|---|
| 1100px and below | The landing hero becomes one column |
| 1000px and below | Dashboard and insights cards stack |
| 900px and below | The navbar becomes a menu, and the feature cards stack |
| 600px and below | Phone layout: expense rows become small cards, form fields stack |

### Forms, notifications and errors

- **Validation:** HTML attributes catch simple mistakes, and the server always checks everything again. A failed form comes back with its values and messages; passwords are never sent back.
- **Notifications:** `flash("...")` shows a message on the next page.
- **Errors:** every HTTP error uses the styled `error.html`.

### Design conventions

- Use the CSS variables; don't write new colors directly in rules. New palettes belong in variables with light and dark values.
- Headings use DM Serif Display and text uses DM Sans. The landing hero uses Inter and its own `--hero-*` colors.
- Green is the brand color. Red means danger or over budget. Amber means caution or sample data.
- Reuse `.card`, `.btn`, `.btn-primary`, `.btn-secondary`, `.btn-danger`, `.form-group`, `.form-input`, `.page` and `.split`.
- Show money with `inr` and dates with `nice_date`.
- Give icon-only buttons an `aria-label`, and never use color alone to carry meaning.
- Label sample data as sample data wherever it appears.
- Check new pages in both themes and at phone width.

---

## 8. Setup and running (Windows PowerShell)

### Open the project

The project is the **inner** `expense-tracker` folder, the one that contains `app.py`:

```powershell
cd "$HOME\OneDrive\Desktop\expense-tracker\expense-tracker"
```

### First-time setup

Create the virtual environment only if there is no `venv` folder:

```powershell
py -3.12 -m venv venv
```

Activate it. `(venv)` then appears in the prompt:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell says running scripts is disabled, allow it for this window only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Install the dependencies:

```powershell
python -m pip install -r requirements.txt
```

### Configure `.env`

This creates the file only if it doesn't exist yet:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -c "import secrets; print(secrets.token_hex(32))"
notepad .env
```

Paste the generated value after `SECRET_KEY=`. Never share it or commit it.

| Variable | Needed? | Meaning |
|---|---|---|
| `SECRET_KEY` | Required in production, recommended locally | Signs sessions. Without it, everyone is signed out whenever the app restarts. |
| `APP_ENV` | Only when deploying | `production` turns off debug mode and demo data, and requires HTTPS cookies and 8-character passwords |
| `MIN_PASSWORD_LENGTH` | Optional | Default 8. Lower it only for local testing. |
| `CONTACT_EMAIL` | Optional | Shown on the privacy page |

### Start, open and stop

```powershell
python app.py
```

Then open <http://127.0.0.1:5001>. The database is created or updated automatically on start. Press **Ctrl+C** in the same window to stop the server.

You can also start it without activating anything:

```powershell
.\venv\Scripts\python.exe app.py
```

### Run the tests

```powershell
python -m pytest                                 # everything, about 40 seconds
python -m pytest tests/test_expenses.py          # one file
python -m pytest -k "budget"                     # tests with "budget" in the name
```

Tests use a temporary database and never touch `expense_tracker.db`.

### Back up the database

Stop the server first, then:

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
Copy-Item expense_tracker.db "backups\expense_tracker-$(Get-Date -Format yyyyMMdd-HHmmss).db"
```

### Common problems

| Problem | Cause and fix |
|---|---|
| "Python was not found", or the Microsoft Store opens | The virtual environment isn't active. Activate it or use `.\venv\Scripts\python.exe`. |
| `can't open file ... app.py` | You are in the outer folder. Go one level down. |
| `No module named 'dotenv'` | The system Python is running instead of the one in `venv` |
| `pip.exe` or `pytest.exe` fails to start | The project folder was moved after `venv` was created. Use `python -m pip` and `python -m pytest`. |
| Port 5001 is in use | Spendly is already running in another window. Stop it there first. |

---

## 9. Git and GitHub workflow

| | |
|---|---|
| **Repository** | <https://github.com/Rao-Deepak/spendly> (remote `origin`) |
| **Main branch** | `main` |
| **Feature branches** | `feature/<short-name>` in lowercase with hyphens, such as `feature/registration`. Add `-01` if the name is taken. |

### State on 27 December 2026

- `origin/main` contains only the database step (pull request #1).
- Local `main` is one commit ahead of it: the `/create-spec` command.
- `feature/complete-app` contains the whole application and is pushed. It has not been merged into `main`.
- `feature/registration`, `feature/registration-01` and `feature/login-security` are older local branches whose commits are all in `feature/complete-app`.

Check the current state with `git status` and `git branch -vv` before relying on this list.

### Everyday steps

Start a feature from an up-to-date `main`:

```powershell
git switch main
git pull origin main
git switch -c feature/short-name
```

> **Until `feature/complete-app` is merged, `main` doesn't contain the application.** Start new branches from `feature/complete-app` instead. This also applies to `/create-spec`, which always starts from `main`.

Review, test and commit:

```powershell
git status
git diff
python -m pytest
git add path\to\file1 path\to\file2
git commit -m "Describe what changed and why"
```

Push and open a pull request:

```powershell
git push -u origin feature/short-name
```

Then open the repository on GitHub, choose **Compare & pull request**, set the base to `main`, describe the change and how it was tested, and create it. The GitHub CLI (`gh`) was not found on this computer, so use the website.

### Never commit

| File | Why |
|---|---|
| `.env` | Contains the secret key |
| `*.db`, `*.sqlite`, `*.sqlite3`, `*.bak`, `backups/`, `database_backups/` | Contain real users' data |
| `venv/`, `.venv/`, `__pycache__/`, `.pytest_cache/` | Generated |
| `.claude/plans/` | Local working notes |

`.gitignore` already excludes these. Don't force-add them, and check `git status` before each commit.

---

## 10. Development history and decisions

### Timeline (from Git, specs and the working copy)

| Date | Work | Where |
|---|---|---|
| 25 Dec 2026 | First commit, then the database layer | Pull request #1, merged into `main` |
| 26 Dec 2026 | Registration, login, logout and a first dashboard | `2ef5c30` |
| 26 Dec 2026 | Expenses, full dashboard, budgets, profile, themes and login security | `a475389` |
| 26 Dec 2026 | Automated tests | `40e23a2` |
| 26 Dec 2026 | Updated docs and the login security spec | `03e37bb` |
| By 27 Dec 2026 | Hero sections, practice list and landing page budget | Commit "Update Spendly with latest features and project documentation" |
| 27 Dec 2026 | Feature cards, Insights page, extra date filters, titles, return-to-page login, finance board, this guide | Same commit |

### Architectural decisions

| Decision | Reason |
|---|---|
| Server-rendered pages and no JavaScript framework | Simple to understand, and works without a build step |
| All routes in one `app.py`, with no app factory | Suits the current size. Consider Flask blueprints only if it becomes hard to work in. |
| SQL only in `database/db.py`, dates only in `periods.py` | One place to check for privacy and for date rules |
| One CSRF check for every POST | New forms are protected by default |
| Charts drawn by the server | No extra library; charts and totals come from the same data |
| Samples kept in code, not in the database | Made-up figures can't mix with real records |

### Database decisions

| Decision | Reason |
|---|---|
| SQLite without an ORM | Required by the first spec, and enough for this project |
| Dates stored as `YYYY-MM-DD` text | Sorts and compares correctly in SQL |
| Amounts stored as REAL | Required by the first spec. Money is checked for two decimals before saving. |
| Duplicate emails caught by the UNIQUE rule | Safe even when two people register at once |
| `title` added as an optional column | Existing expenses stayed untouched. They are listed by description, or by category. |

### Deliberately postponed

The login security spec leaves out password reset, two-factor login and server-side session storage.

### Lessons learned

- **Back up and stop the server before changing the schema.** Saving `db.py` while it runs changes the real database.
- **Try changes on a copy of the database** by pointing `db.DB_PATH` at it before importing `app`, as `tests/conftest.py` does.
- **In tests, `user` and `browser` are the same browser.** Once a test uses `user`, `browser` is signed in too. Create a separate `Browser()` to act as a visitor.
- **Don't adjust percentages to total exactly 100.** An early version of the board did, and one category disagreed with the Insights page.
- **Check phone layouts by eye.** Tests passed while text overlapped on the finance board.
- **The walkthrough video is a snapshot.** It shows the screens as they were on 27 December 2026. Record it again after big UI changes, with a throwaway database and a made-up account.
- **Compare figures with separate SQL**, not with the same functions that produced them.

---

## 11. Current status and roadmap

### A. Completed and verified

**Verified by automated tests** (139 passing on 27 December 2026):

| File | Tests | Covers |
|---|---|---|
| `tests/test_auth.py` | 46 | Accounts, sessions, CSRF, login limit, safe redirects, profile, errors, theme cookie, production settings |
| `tests/test_expenses.py` | 32 | Add, edit, delete, validation, ownership, search, filters, pagination, title migration |
| `tests/test_dashboard.py` | 25 | Period boundaries, totals, comparisons, budget, chart grouping |
| `tests/test_insights.py` | 15 | Feature cards, analytics, every period, samples |
| `tests/test_landing_board.py` | 12 | Board figures, edits and deletes, empty states, privacy |
| `tests/test_landing.py` | 9 | Hero sections, the landing page budget and the walkthrough video |

**Also checked in Chrome** on 27 December 2026, using a copy of the database:

- signing in and returning to the wanted page
- adding, editing and deleting an expense, with the finance board compared to separate SQL each time
- filtering expenses, and the browser refusing an invalid date range
- Insights and the finance board in light and dark colors, on desktop and at phone width

Registration, profile changes, password changes and the budget forms were **not** part of that browser check. They rely on the automated tests.

### B. Partially implemented features and known issues

**Partial**

| Item | Detail |
|---|---|
| Deployment | Production settings exist, but there is no production web server, hosting setup or automatic backup. `python app.py` always starts Flask's development server. |
| Browser JavaScript | `main.js` and `landing.js` have no automated tests |

**Known issues and limits**

| Issue | Effect |
|---|---|
| Editing or deleting returns to the unfiltered list | The search and filters in use are lost |
| Search ignores upper and lower case only for English letters | Searching `CAFÉ` doesn't find `Café` |
| The privacy policy doesn't mention expense titles | The policy is slightly out of date |
| No password reset | Someone who forgets their password can't get back in |
| No email verification | Accounts can be made with someone else's address |
| Registration has no attempt limit and says if an email is registered | An outsider can check whether an email has an account |
| Behind a reverse proxy, everyone would share the proxy's IP address | The login limit needs Werkzeug's `ProxyFix` when deployed |
| `/dashboard` and `/insights` open about 20 short database connections per page | Fine locally; worth combining if traffic grows |
| Demo data uses the computer's date, not Indian time | Matters only when creating a new database around midnight |
| `/seed-user` and `/seed-expense` write to the real local database | Back up first. `/seed-expense` was written before titles existed and expects `python3`, so check what it generates. |
| The database is in a OneDrive folder | Syncing while the app is writing could cause locks or conflicts |

### C. Remaining roadmap

This order is a **recommendation** based on the state above, not a list the owner has approved. Confirm priorities before starting.

| Order | Work | Depends on | Why here |
|---|---|---|---|
| 1 | Review and merge `feature/complete-app` into `main` | Nothing | Makes `main` a safe starting point |
| 2 | Small fixes: keep filters after edit and delete, update the privacy policy | 1 | Quick improvements to finished features |
| 3 | Run the tests automatically on GitHub | 1 | Catches mistakes in every later step |
| 4 | Deployment: production server, HTTPS, `ProxyFix`, backups | 1, 3 | Needed before real users |
| 5 | Email sending, then password reset and email verification | 4 | Both need email |
| 6 | Export expenses as CSV, and let users delete their account | 1 | Gives people control of their data. Account deletion must remove expenses and budget first. |
| 7 | Category budgets | 1 | Extends `budgets` and `budget_meter` |
| 8 | Recurring expenses | 4 | Needs a scheduled job or a check at sign-in |
| 9 | Custom categories | 7 | Affects validation, icons, chart colors and category budgets, so it needs its own design |

**Already built, so don't build again:** date filters, search, sorting, charts, month comparison, budget warnings, CSRF protection, the login limit and dark mode.

---

## 12. How Future AI Assistants Should Work on Spendly

1. Read `PROJECT_GUIDE.md` before making significant project changes.
2. Read `CLAUDE.md` for project-specific development instructions.
3. Inspect the actual code before assuming a feature exists. This guide can be out of date.
4. Reuse existing functions, routes and templates wherever possible. Check `_macros.html`, `periods.py` and `database/db.py` first.
5. Do not unnecessarily rewrite the architecture.
6. Do not create duplicate files, routes, database tables or functionality.
7. Preserve existing users and expenses. Back up before any schema change, and test on a copy.
8. Never upload `.env`, database files or private user data to GitHub.
9. Update this guide whenever architecture, routes, database schema or major features change.
10. Keep implementation status accurate. Say what was tested and what was not.
11. Test changes before marking a feature complete.
12. Explain important changes and their impact.

### Checklist for a new feature

- [ ] Private pages have `@login_required` below `@app.route`.
- [ ] Every POST form has `{{ csrf_field() }}`.
- [ ] New queries are in `database/db.py`, use parameters and filter by `user_id`.
- [ ] Dates use `today()` from `periods.py`.
- [ ] The server validates everything the browser validates.
- [ ] Tests cover normal use, bad input, empty data and another user's data.
- [ ] The page works in light mode, dark mode and at phone width.
- [ ] All tests pass, and this guide is updated.

---

## 13. Maintaining this guide

Update it in the same change as the code:

| When this changes | Update |
|---|---|
| Database schema | Section 4 |
| Architecture or request handling | Section 3 |
| Files added, renamed or removed | Section 2 |
| Routes or query parameters | Section 6 |
| Features, fixes or known issues | Sections 5 and 11 |
| Design or shared components | Section 7 |
| Dependencies, settings or setup | Sections 1 and 8 |
| Branches merged or workflow changed | Section 9 |
| A decision worth remembering | Section 10 |

Then change the date at the top. Never add passwords, keys, email addresses or records from the database.
