# Spec: Registration

> **Superseded in part (2026-12-26):** login, logout and sessions were built together with registration.
> Where this spec differs, the following applies:
> - Registering logs the user in and redirects to `/dashboard`, not to `/login?registered=1`. There is no success message on the login page and no `.auth-success` style.
> - `/login` accepts POST, `/logout` clears the session, and `/dashboard`, `/profile` and `/expenses/...` require login.
> - The form has a Confirm Password field; a mismatch returns 400 with "Passwords do not match."
> - A duplicate email returns 409 with "This email is already registered. Please log in.", or "You are already registered. Please go to your dashboard." if that user is logged in. Both messages link to the page they name.
> - The minimum password length is 8, and `MIN_PASSWORD_LENGTH` can lower it for local testing.
> - Sessions use `SECRET_KEY` from the environment or `.env`, which adds the `python-dotenv` dependency.

## Overview
Make the existing "Create your account" form work. The form at `/register` already POSTs a name, email and password, but the route accepts GET only, so submitting it returns 405. This step adds the POST handler: it validates the input, hashes the password, stores the new user in the `users` table and sends them to the sign-in page. It follows the database setup in Step 1 and comes before login and logout in Step 3, which need real accounts to sign in to. Registering does not sign the user in, because sessions do not exist until Step 3.

## Depends on
- Step 1: Database setup (`get_db()`, `init_db()` and the `users` table).

## Routes
- `GET /register` — show the registration form (already exists, behaviour unchanged) — public
- `POST /register` — validate the form and create the user — public

`GET /login` keeps its current URL and methods, but shows a success message when the query string contains `registered=1`. Handling `POST /login` is out of scope and belongs to Step 3.

### `POST /register` behaviour
Check in this order and stop at the first failure:

| Check | Error message | Status |
| --- | --- | --- |
| Name, email or password is missing or empty | All fields are required. | 400 |
| Email is not in a basic `name@domain.tld` shape | Please enter a valid email address. | 400 |
| Password is shorter than 8 characters | Password must be at least 8 characters. | 400 |
| Email is already registered | An account with this email already exists. | 409 |

- On failure, render `register.html` again with `error`, keeping the entered name and email. Never send the password back.
- On success, insert the user and redirect (302) to `/login?registered=1`.

## Database changes
No database changes. The `users` table in `database/db.py` already has `name`, `email` (`NOT NULL UNIQUE`), `password_hash` and `created_at` (set by default).

## Templates
- **Create:** none
- **Modify:**
  - `templates/register.html`
    - Refill the name and email inputs after an error.
    - Add `minlength="8"` to the password input, matching its "Min. 8 characters" placeholder.
    - Change the form's hardcoded `action="/register"` to `url_for('register')`.
  - `templates/login.html`
    - Show a success message above the form when the user has just registered.

## Files to change
- `app.py` — accept GET and POST on `/register`, add the handler, and pass the registered flag to `login.html`
- `database/db.py` — add a `create_user(name, email, password)` helper that hashes the password, inserts the row and returns the new user's id
- `templates/register.html` — as above
- `templates/login.html` — as above
- `static/css/style.css` — add an `.auth-success` rule next to `.auth-error`
- `CLAUDE.md` — update the "Not implemented yet" section, which still describes `database/db.py` as unwritten and `/register` as GET only

## Files to create
None, apart from this spec.

## New dependencies
No new dependencies.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (`generate_password_hash`); never store, log or display the plain password
- Use CSS variables — never hardcode hex values (`.auth-success` can use `--accent-light` and `--accent`)
- All templates extend `base.html`
- Get connections from `get_db()` and always close them, following the `closing(get_db())` pattern in `database/db.py`
- Trim whitespace from the name and email. Do not trim or alter the password
- Convert the email to lowercase before saving, because the `UNIQUE` constraint is case-sensitive
- Detect duplicates by catching `sqlite3.IntegrityError` from the insert, so two simultaneous sign-ups cannot cause a 500 error
- Validate on the server even though the browser also validates
- Do not add sessions, `flash()` or a `secret_key`; those belong to Step 3
- Leave the placeholder routes unchanged

## Definition of done
Start the app with `venv/Scripts/python.exe app.py` and open http://127.0.0.1:5001. The browser blocks some invalid input itself, so test the server checks with `curl` or by removing the HTML attributes in dev tools.

- [ ] `GET /register` shows the form with no error message
- [ ] Submitting a valid name, new email and 8-character password redirects to `/login?registered=1`, which shows a success message
- [ ] Opening `/login` directly shows no success message
- [ ] The new row in `users` has the right name and email, a `created_at` value, and a hash rather than the plain password in `password_hash`
- [ ] A POST with any field missing, empty or (for name and email) only spaces returns 400 with "All fields are required."
- [ ] A POST with the email `notanemail` returns 400 with "Please enter a valid email address."
- [ ] A POST with a 7-character password returns 400 with "Password must be at least 8 characters."
- [ ] Registering `demo@spendly.com` returns 409 with "An account with this email already exists."
- [ ] Registering `DEMO@Spendly.com` is also rejected as a duplicate
- [ ] After any failed attempt, the name and email are still filled in, the password is empty, and no row was added to `users`
- [ ] A name such as `O'Brien` or `<b>Test</b>` is saved as typed and is shown as plain text when the form is refilled
- [ ] The landing, login, terms and privacy pages still load
