---
description: Create a single dummy Indian user in the Spendly database
allowed-tools: Read, Bash
---

Read `database/db.py` and `app.py` first to understand:
- The users table schema.
- The `get_db()` helper.
- The database file location.

Then create and execute a temporary Python script using the project's virtual environment Python:

`venv/Scripts/python.exe`

The script must:

1. Generate a realistic random Indian user:
   - Select a first name and last name from a list of common Indian names across different regions.
   - Generate an email using the name and a random 2–3 digit suffix, for example `rahul.sharma91@gmail.com`.
   - Set the password to `password123`.
   - Hash the password using Werkzeug's `generate_password_hash()`.

2. Check whether the generated email already exists in the users table.
   - If it exists, generate another email.
   - Repeat until a unique email is found.

3. Insert the user into the database:
   - Use the existing `get_db()` helper from `database/db.py`.
   - Use parameterized SQL with `?` placeholders.
   - Let the database generate `created_at` using its existing default.
   - Commit the transaction.
   - Close the database connection properly.

4. Print the following confirmation:
   - User ID
   - Name
   - Email
   - Password: password123

5. Handle errors properly:
   - Roll back the transaction if insertion fails.
   - Close the connection even if an error occurs.
   - Do not modify existing users or expenses.

Important:
- Do not create or modify database tables.
- Do not insert duplicate users.
- Do not hardcode the generated user's email.
- Use the existing database file; do not create another database.
- Remove the temporary script after successful execution.
