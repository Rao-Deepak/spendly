# Spec: Login Security

## Overview
Harden the login, registration and logout flow that was built together with Step 2. Login already works, but an audit found three gaps: the forms accept POSTs from other websites (no CSRF protection), wrong passwords can be tried without limit, and logout is a plain GET link that any page can trigger. This step closes those gaps. It comes before the profile and expense pages (Steps 4 and 7 to 9) because their forms change user data and will reuse the same CSRF protection.

Out of scope: password reset, two-factor login, server-side session storage, and the deployment settings (debug mode, HTTPS-only cookies, security headers and the seeded demo account).

## Depends on
- Step 1: Database setup.
- Step 2: Registration, including the login, logout, session and dashboard work in commit `2ef5c30` on `feature/registration-01`. **This branch started from `main`, which does not contain that commit yet. Bring it in before implementing anything here.**

## Routes
- `POST /logout` — clear the session and redirect to `/login` — logged-in (harmless if already signed out)

This replaces `GET /logout`, which must return 405 afterwards.

Changed behaviour on existing routes:
- `POST /login` — checks the CSRF token and the attempt limit — public
- `POST /register` — checks the CSRF token — public

### CSRF protection
- Keep a random token (`secrets.token_urlsafe(32)`) in the session, created the first time a form needs it.
- Give templates a `csrf_token()` function, and put its value in a hidden `csrf_token` field in every POST form.
- Check every POST in one `before_request` hook, so future forms are protected by default. Compare with `hmac.compare_digest`.
- Skip the check when `request.endpoint` is `None`, so unknown URLs still return 404 and wrong methods still return 405.
- If the token is missing or wrong, change nothing and return 400 with a styled page: "Your session has expired. Please go back, reload the page and try again."
- `log_in()` clears the session, so the user gets a new token after login.

### Login attempt limit
- Allow 5 failed attempts for the same email and IP address (`request.remote_addr`) within 15 minutes.
- After that, return 429 with "Too many failed attempts. Please try again in 15 minutes." Do not check the password, even if it is correct.
- Do not count attempts made while blocked, so the block ends once the earlier failures are older than 15 minutes.
- Treat unknown emails exactly like known ones, so the limit does not reveal who has an account.
- A successful login deletes the failures for that email and IP address.
- Empty submissions (400) and CSRF failures do not count.

Using the email and IP address together stops an attacker from locking a user out from elsewhere. It does not stop attacks spread over many addresses. Behind a reverse proxy, `remote_addr` is the proxy's address unless Werkzeug's `ProxyFix` is configured, which belongs to deployment.

## Database changes
One new table. `database/db.py` currently has only `users` and `expenses`, and neither changes.

**`login_attempts`** (failed logins only)

| Column | Type | Constraints |
| --- | --- | --- |
| id | INTEGER | Primary key, autoincrement |
| email | TEXT | Not null, lowercase as submitted |
| ip_address | TEXT | Not null |
| attempted_at | TEXT | Not null, default `datetime('now')` (UTC) |

- Add an index on `(email, ip_address, attempted_at)`.
- Create both in `init_db()` with `IF NOT EXISTS`, so existing databases gain them on the next start without losing data.
- Never store the attempted password.

## Templates
- **Create:**
  - `templates/error.html` — a simple page showing a title and message, used for the CSRF error
- **Modify:**
  - `templates/login.html` — add the hidden `csrf_token` field
  - `templates/register.html` — add the hidden `csrf_token` field
  - `templates/base.html` — replace the "Sign out" link with a small POST form containing the token and a button that looks the same as the current link

## Files to change
- `app.py` — CSRF token and hook, attempt limit in `login()`, POST-only `logout()`
- `database/db.py` — the new table and index, plus helpers to record a failure, count recent failures and clear them; recording a failure also deletes rows older than 15 minutes
- `templates/base.html`, `templates/login.html`, `templates/register.html` — as above
- `static/css/style.css` — make `.nav-cta` look the same on a `<button>` as on a link
- `CLAUDE.md` — document the CSRF field that every POST form needs, the attempt limit and POST-only logout

## Files to create
- `templates/error.html`

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Get connections from `get_db()` and always close them, using `with closing(get_db()) as conn, conn:` for writes
- Keep the limit (5) and the window (15 minutes) as named constants
- Compare times in SQLite with `datetime('now', ?)`, so everything stays in UTC
- Never log or display passwords or CSRF tokens
- Keep the existing error messages, status codes and page design
- Do not change existing users or expenses
- Leave the placeholder routes unchanged

## Definition of done
Start the app with `venv/Scripts/python.exe app.py` and open http://127.0.0.1:5001.

- [ ] Registering, logging in and signing out all still work in the browser
- [ ] The page source of `/login` and `/register` contains a hidden `csrf_token` field with a value
- [ ] A POST to `/login`, `/register` or `/logout` without a token returns 400 with the styled error page
- [ ] A POST with a wrong token, or a token from another browser session, returns 400
- [ ] A rejected registration adds no row to `users`, and a rejected logout leaves the user signed in
- [ ] Opening `/logout` in the address bar returns 405 and leaves the user signed in
- [ ] "Sign out" looks the same as before on desktop and at 375px wide, and works with the keyboard
- [ ] Five wrong passwords each show "Invalid email or password."; the sixth attempt returns 429 with the "Too many failed attempts" message
- [ ] While blocked, the correct password is also refused, and the block survives an app restart
- [ ] While one email is blocked, a different email can still log in
- [ ] An unknown email is blocked after five failures in the same way
- [ ] After the `attempted_at` values are moved back 16 minutes in a test database, login works again
- [ ] Four failures followed by a successful login reset the count
- [ ] `login_attempts` exists after a restart, contains no passwords, and existing users and expenses are unchanged
- [ ] An unknown URL still returns 404 for both GET and POST
- [ ] The landing, terms, privacy and dashboard pages still load
