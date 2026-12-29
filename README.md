# GigRoute · Pune

[Open the read-only demo](https://gigroute-pune.cottonwoodpecker1024.chatgpt.site) | [Architecture](docs/architecture.md) | [Model evaluation](docs/intelligence/README.md)

GigRoute helps delivery partners compare shifts by expected take-home pay and travel distance. Companies can publish shifts, review applicants and plan staffing. Admins can review accounts, moderate listings and monitor model performance.

## Try all three roles locally

The hosted preview shows Partner, Company and model results. For the interactive Admin, Company and Partner dashboards, run these commands from the repository root on Windows with Python 3.11, Node.js 22 and Google Chrome installed.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\Interview-Demo.cmd
~~~

The launcher signs in three separate Chrome windows with temporary accounts. Keep the terminal open. Use Alt+Tab to switch roles. Closing all three windows ends the session. Restarting creates fresh sample data. No Google credentials are needed for this walkthrough.

1. In **Company**, open Listings and find the Kothrud Fresh morning shift.
2. In **Partner**, compare Marketplace offers and explore Daily plan. Apply to the Kothrud Fresh shift if eligible.
3. In **Company**, refresh Applications and review the request. In **Partner**, refresh to check the decision.
4. In **Admin**, open Accounts, Applications and the model results. For staffing, distinguish estimated supply from confirmed assignments.

The simulation includes 500 fictional partners, 2,000 opportunities and 10,000 historical earnings records. The demo uses processed CSVs and fitted models. Map tiles and road routing require an internet connection.

## Regular application

**Simulation only.** The marketplace uses a fixed 28 December 2026 reference date, fictional profiles and synthetic shift outcomes. Use fictional details. Estimates do not guarantee income or availability.

**29 December 2026** · [Requirements, progress and remaining work](docs/project-status.md) · [Demo walkthrough](docs/demo.md)

![GigRoute landing page](docs/screenshots/gigroute-home.png)

## AI and maps

See the [new evaluation and reproduction steps](docs/intelligence/README.md). Partners can compare pay after pickup and review earnings ranges. Companies can switch between expected and low supply, explore shortage hotspots and plan with a 14-day calendar.

## Run locally on Windows

Use Python 3.11, Node.js 22 and PowerShell in the extracted project folder. Only load trusted Joblib files.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m gigroute.auth
.\run.ps1
~~~

Run the auth command once to create the first administrator privately. Skip it if already provisioned. Open [GigRoute](http://127.0.0.1:8000). For subsequent launches use just the last command. If PowerShell scripts are disabled, run the equivalent command directly.

~~~powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m gigroute.serve
~~~

First startup seeds database/gigroute.sqlite3 from six processed CSVs. Restarting reuses the same file. Existing password accounts keep their login and status. Startup upgrades earlier databases to version 5 in place. Back up an existing database with the app stopped before upgrading.

## Returning users and recovery

Choose **Sign in → Google sign-in and registration** and use the same Google account. Approved users open their dashboard. Pending applicants can refresh their status. For a local password account, choose **Sign in**. Public registration never creates administrators.

The local database owner can reset the existing admin password from an interactive PowerShell window with `.\.venv\Scripts\python.exe -m gigroute.reset_admin`. Enter the admin email and a new password of 15–128 characters twice. This command changes the local administrator password only. Keep access to the machine private.

## Demo company access

Open **Admin → Demo companies**. On a fresh database choose **Provision unowned demo accounts** once. Open **Applications** to review pending demo applications. Decisions affect the same listings and partners as the company dashboard.

- For a separate company login, use **Set demo password** or **Reset demo password**. Sign in with the displayed demo email and your chosen password through **Sign in**. The demo email is a local identifier only.
- For an existing approved company, select its account and click **Save manager**. That user can switch businesses through **Manage company**. Linking grants full management of the selected demo company. Choosing **Unassigned** and saving revokes that delegation and leaves the separate demo login intact.

## Google sign-in

1. Create a Google OAuth web client and add `http://127.0.0.1:8501/oauth2callback` as an authorized redirect URI. Add your Gmail test users if the consent screen is in testing.
2. Copy [.streamlit/secrets.example.toml](.streamlit/secrets.example.toml) to `.streamlit/secrets.toml`. Enter the client ID, client secret and a unique cookie secret generated with `py -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep this file private.
3. Restart GigRoute and open http://127.0.0.1:8000. Use **Register with Google** with a verified Gmail account. Allow location access, capture a single position and submit the form. A separate browser profile can sign in as administrator and open **Registrations** to approve or reject. Applicants can refresh their status.
4. If the session expires, choose **Google sign-in and registration**. A matching legacy email requires the existing password login. A new Google identity does not take over an existing account.
5. Use sample uploads only. The demo stores address, coordinates and files in the local SQLite database without application-level encryption. Keep the database private. GPS is reported by the browser. The admin checks documents and GSTIN manually.

Partners submit vehicle age and one photo. Motor vehicles also require a licence number, licence image or PDF and registration number. Businesses and local shops provide a GSTIN. Each file is limited to 5 MB.

## Explore

| Role | Dashboard | Guide |
| --- | --- | --- |
| Partner | [Recommended shifts](docs/screenshots/partner.png) | [Partner guide](docs/day9_partner.md) |
| Company | [Workforce](docs/screenshots/company.png) | [Company guide](docs/day8_company.md) |
| Administrator | [Analytics](docs/screenshots/admin.png) | [Administration](docs/day11_admin.md) |

See the [demo walkthrough](docs/demo.md), [architecture](docs/architecture.md), [model evaluation](docs/methodology.md) and [map guide](docs/day10_maps.md).

## Verify the release

~~~powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
~~~

The release includes prepared data, fitted models and evaluation reports. Original CSVs stay private to the source workspace. Import and correction notebooks that read data/raw require those original files. The application runs without them.

## Deployment boundaries

The launcher binds only to localhost. Stop with Ctrl+C. Keep the SQLite file on a writable persistent disk and back it up while the app is stopped. Never commit the runtime database, credentials or virtual environment. Before moving to a remote host, choose a persistent volume for database/, configure HTTPS and restrict access to the demo. A fresh ephemeral filesystem loses accounts and applications.

Registration requires a browser location reading. After approval, manual map search works without GPS. Map tiles need internet access. Requesting an OSRM route sends both endpoints to a third party. Use synthetic locations during demos. No background tracking, payments or real dispatch.
