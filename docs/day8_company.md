# Day 8 | Company dashboard

[Streamlit portal](../gigroute/company_ui.py) · [SQLite services](../gigroute/company.py) · [Tests](../tests/test_company.py)

## 8.1 Access and navigation

Use [Day 7 setup](day7_accounts.md) to create the first administrator locally.
Use a verified Gmail account for a new business or local shop. Enter the
business name, category, GSTIN and address, capture GPS, and submit for
manual approval. GSTIN validation checks format only. After approval open Overview. A new account starts with no warehouses.
Imported companies are independent simulated entities. Choosing a matching
company name does not grant access to their sites. Use [demo access](../README.md#demo-company-access)
to sign in separately or select a delegated business under **Manage company**.

The authenticated session supplies the user ID. Each service checks the
current role and approval and scopes records to the corresponding company.
Each write runs in a SQLite transaction.

## 8.2–8.3 Profile and warehouse setup

Update the display name and category under Profile. Approval and login
identity stay unchanged. In Warehouses choose an area, then enter a pickup
name, latitude, longitude and default radius in km. Use Edit to correct a
site. New points default to area centers. A point beyond 2 km from the
center raises a review warning under Workforce. A site with linked listings
keeps its area to preserve historical references.

## 8.4–8.5 Workforce

Nearby counts use current availability, preferred shift, the most recent
consented location or a home-area center, and the smaller of the warehouse
search radius and each partner's travel limit. An optional checkbox restricts
the count to partners who prefer the pickup area. The company sees aggregate
counts only. Distances are straight-line estimates. No background GPS is used.

Forecasts use the Day 5 simulation for 28 December 2026 through 10 January
2027. The cached grid is independent of the selected radius. The portal
re-queries this company's published requirements across all its warehouses in
the selected area. The gap is max(0, total required + extra planned − rounded
forecast). Extra planned positions are a temporary scenario, not a new offer.
Home-area supply is shared across employers. The estimate does not establish
actual staffing, and the model does not update from new account registrations.

## 8.6–8.8 Listings and decisions

Publish a 4–6 hour shift at 06:00, 12:00 or 18:00 Pune demo time. Set
per-delivery and fixed pay, forecast workload and distance, conditional bonus
and order threshold, total required and remaining vacancies. Set both bonus
fields to zero for no bonus. The demo starts at midnight on 28 December.

Edit published listings before pending or accepted commitments. Deactivate
closes applications, zeroes vacancies and rejects outstanding pending
applications. Accepted records remain. Accepting a pending application checks
for overlapping accepted shifts and reduces vacancies once. Filling the last
position rejects remaining pending requests. Rejection alone consumes no
vacancy. BEGIN IMMEDIATE obtains the write lock before checking capacity.
Open **Applications** and click **Refresh applications**. Select the pending
partner and warehouse under **Review application**, then accept or reject.
These controls appear only while a pending application exists.

## 8.9 Verification

Run the following commands from the project root with the local environment.

~~~powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_company.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
~~~

The UI test uses an isolated database. It edits a profile, adds a warehouse,
loads forecasts, publishes and edits a listing, inserts a test application,
accepts it and verifies that open positions fall from six to five before
closing the listing. Other tests cover suspended and unrelated accounts,
overlap checks, capacity, invalid coordinates and combined demand.

In the original simulation, a Kothrud center search at 7 km returned 86
profiles across preferred shifts, 27 using area-center fallback. Two Kothrud
morning shifts requiring 20 each gave a combined forecast gap of 13 against
27 predicted workers. These are different populations and time horizons.
