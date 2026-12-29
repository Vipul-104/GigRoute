# Day 7 | Local SQLite marketplace accounts

## 7.1–7.2 Structure

[Schema](../database/schema.sql) · [Database setup](../gigroute/database.py) · [Authentication](../gigroute/auth.py) · [Streamlit](../app.py)

~~~mermaid
erDiagram
    users ||--o| verification : submits
    companies ||--o| demo_companies : enables
    users o|--o{ demo_companies : manages
    users o|--o| companies : owns
    users o|--o| partners : owns
    companies ||--o{ warehouses : operates
    warehouses ||--o{ opportunities : hosts
    partners ||--|| partner_availability : sets
    partners ||--o{ location_updates : permits
    partners ||--o{ applications : submits
    opportunities ||--o{ applications : receives
    partners ||--o{ earnings_logs : records
    opportunities ||--o{ earnings_logs : identifies
~~~

The application creates a linked profile for each new company or partner.
Admins have no linked business or partner profile. Imported partners have no login.
Admins can enable separate logins for the eight imported companies. A repeated name does not grant
access to a seeded profile. Use the user ID from the authenticated server
session and derive profile ownership from require_role on every privileged action.

## 7.3–7.5 Import

Use Python 3.11 and requirements.txt. In PowerShell at C:\GigRoute run

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.database
~~~

The app also initializes the database on startup. SQLite stores eleven application tables in
database/gigroute.sqlite3. Use database.connect for every connection to enable
foreign keys. Startup initializes version 5 or upgrades versions 1 through 4 without reseeding.
See [storage and delegated access](architecture.md#storage-and-delegated-access). Refreshing CSVs does not replace the database. Back up the database
before future schema migrations. Keep the file local and out of version control.

The first import reads the corrected data/processed release. It inserts 8
companies, 20 warehouses, 500 partners, 500 current availability rows, 343
consented synthetic coordinates, 2,000 opportunities and 10,000 simulated
earnings. The imported location timestamps represent import time. Revoking
location consent deletes that partner's coordinates. Updates require a new
consented insert. Earnings are linked to offers and are never verified payments.
The 2,700 area-level historical observations remain a forecasting CSV.
They cannot establish individual attendance. SQLite creation timestamps use UTC.
Imported listing timestamps use the Pune demo clock.

## 7.6–7.8 First sign-in

In a private, interactive PowerShell terminal run the first command once.
The password prompt hides what you type. Use 15 to 128 characters. Run the
second command when the local server is stopped.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.auth
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1 --server.headless=true
~~~

Open [GigRoute](http://127.0.0.1:8501). Follow the [Google setup](../README.md#google-sign-in).
Choose Partner or Company, sign in with verified Gmail and capture one GPS reading.
Use sample documents and a simulated location. New applicants see Pending until
the administrator reviews their submission under Registrations. Refresh status
after review. New partners start unavailable with ongoing location sharing off.
Return using the same Google account. A matching email alone cannot claim a legacy account.

Passwords use a unique random 16-byte salt, PBKDF2-HMAC-SHA256 with 600,000
iterations and constant-time digest comparison. See the
[OWASP password storage guide](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
Five consecutive failed attempts trigger a five-minute account cooldown.
The login form returns a generic error. Signing out clears Streamlit session
state. These password rules apply to local logins. Google accounts authenticate
through Google. See [admin recovery](../README.md#returning-users-and-recovery)
for the local reset command. Keep this demo on localhost.

## 7.9 Verification

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
~~~

[Account tests](../tests/test_accounts.py) use temporary SQLite files. Coverage
includes repeat setup, bad references, duplicate applications, consent removal,
registration rollback, duplicate email, unique salts, cooldown, disabled users,
role denial and the Streamlit approval flow. See the [current test summary](project-status.md).
