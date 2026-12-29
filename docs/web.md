# GigRoute web dashboard

Run `./run.ps1` from the repository root after installing the Python requirements and Node.js 22. The first run installs the locked frontend dependencies and builds the export. To rebuild after frontend edits use `./run.ps1 -Rebuild`. Both commands use the same launcher as `./run-web.ps1`.

Open [GigRoute](http://127.0.0.1:8000). The local FastAPI process serves the Next.js export, APIs and Google callback together. With the existing redirect URI it listens on 127.0.0.1 ports 8000 and 8501. Stop old servers on those ports before launching. If needed, `./run.ps1 -Classic` starts the preserved Streamlit UI separately on port 8536. Use the new site for Google access.

## Account access

- Existing local passwords work under Sign in. Google access uses the verified Gmail identity and the client configured in the local .streamlit/secrets.toml file. No credentials are embedded in the web export.
- Google applicants capture a location and submit a company GSTIN or partner vehicle evidence. Use sample documents only. Each file is limited to 5 MB. Administrators can download documents for pending review under Registrations. Users can refresh their status after approval.
- The database stores registration records and files locally without application-level encryption. Keep the database and secrets private. Sessions use opaque HttpOnly cookies and expire on server restart, after eight hours, or earlier at Google token expiry.
- Partner and company preview cards use simulated CSVs. They have no account write controls.

## Workspaces

Partners can edit preferences, share or revoke location, compare trips, plan daily earnings, apply, start approved work and submit earnings reports. The dashboard polls every ten seconds while visible. Map tiles require internet access. Requesting a road route sends start and pickup coordinates to public OSRM. GPS previews do not update the saved location. Pickup directions open Google Maps.

Companies can edit warehouses, business details and published shifts, review applications, and switch to assigned demo companies. The supply map compares 14 days of shared area supply to the selected company's requirements. It also supports lower supply and additional staffing scenarios. Nearby workforce results are aggregated. The seven-day delivery forecast estimates reported volume across companies. Check local orders before staffing.

Admins can manage accounts, registrations, demo access, listings, application decisions for demo companies, and model monitoring. User access and company assignments are checked server-side for each operation.

## Tests

Run `.venv/Scripts/python.exe -m unittest discover -s tests` for the Python suite. After building the frontend, `.venv/Scripts/python.exe -m tests.web_browser` starts an isolated temporary database and runs password login checks in headless Chrome. With the main server running, `npm.cmd --prefix frontend run smoke` covers desktop and mobile previews and `node frontend/delivery-smoke.mjs` exercises the notification UI with simulated responses. Google provider responses and road geometry are mocked in the automated workflow tests.
