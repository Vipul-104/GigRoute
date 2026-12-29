# GigRoute requirements and progress · 29 December 2026

The current milestone is a **local simulation**. The Pune workflow supports registration, review, shift selection, company decisions, earnings reports and workforce forecasts. Google sign-in is real. Marketplace dates, shifts, model training data and operational outcomes are simulated. The demo clock starts on 28 December 2026.

[Setup](../README.md) · [Five-minute walkthrough](demo.md) · [Architecture](architecture.md) · [Model results](methodology.md)

## Delivered requirements

| Area | Current behavior | Where to check |
| --- | --- | --- |
| Homepage | Three role cards, returning account sign-in, black background, orange and violet accents, original courier artwork, logo and sample map switch. Navigation focuses on delivery operations. | [Desktop](screenshots/gigroute-home.png), [mobile](screenshots/gigroute-mobile.png), [trip preview](screenshots/gigroute-trip-preview.png). |
| Authentication | New partners and businesses use verified Gmail through Google. Sign in again with the same account to resume. Existing password accounts stay separate. Expired Google sessions offer another sign-in. | [Accounts](day7_accounts.md) |
| Partner registration | Name, address, one GPS reading, work preferences, vehicle type, age and one photo. Motor vehicles also require a driving licence number, licence file and registration number. Bicycles are exempt from those three fields. | [Partner](day9_partner.md) |
| Company and local shop registration | Business name, category, GSTIN, address and one GPS reading. GSTIN format is checked locally. Admin reviews identity and address evidence manually. | [Company](day8_company.md) |
| Approval | Applicants see their status until approved. Administrators can approve or reject, suspend or restore accounts, moderate listings and inspect analytics. Admin creation and password reset use local commands. | [Administration](day11_admin.md) |
| Demo companies | Eight imported businesses retain their IDs, warehouses and applications. Admins can review directly, assign a local demo password or delegate management to an approved company account. | [Demo access](../README.md#demo-company-access) |
| Shift matching | Partners save availability, filter by company, area or shift, compare expected pay and pickup distances and apply to individual shifts. The company accepts or rejects. Acceptance checks capacity and overlapping commitments. | [Walkthrough](demo.md) |
| Earnings | Before applying, inspect predicted take-home, pay per hour, target and alternatives. Overview and Earnings group self-reports and unreported accepted-shift estimates by scheduled day. Reporting replaces that shift’s estimate. | [Earnings tests](../tests/test_partner.py) |
| Company planning | Manage warehouses, publish and edit eligible shifts, review applicants and compare staffing demand against 14-day forecasts. | [Company tests](../tests/test_company.py) |
| Maps | Trip map shows nearby pickups, estimated pay, distance and optional road routing. Supply map shows warehouses, approximate nearby counts, area forecasts and staffing gaps. Companies see aggregate supply only. | [Maps](day10_maps.md) |

## AI behavior to preserve

- Evaluate eligibility before ranking. The current score weights are 40% earnings, 25% location, 20% shift preference and 15% incentive. Model predictions and the ranking formula serve different purposes.
- The earnings model estimates net pay before fixed shift pay. Add fixed pay once. Commuting costs are excluded. Daily estimates use the current operating cost rate. Self-reports are unverified.
- The workforce model estimates area supply by date and shift. Compare concurrent requirements across the whole area once. Nearby availability uses the current database and a warehouse radius.
- The [latest comparison](intelligence/README.md) reports ₹110.99 mean absolute earnings error and 3.04 partners mean absolute error for the fixed 14-day forecast. The new pay model uses the advertised bonus threshold. The staffing forest remains in use. The dashboard shows error ranges, possible losses, pickup-adjusted pay and a 14-day staffing calendar.

## Verification at this checkpoint

The Python 3.11 environment passed all 57 automated tests on 29 December 2026. The suite covers temporary SQLite databases, account authorization, registration and review, demo delegation, shift capacity, reporting, ranking, model inference and map behavior. Google responses and external routing are simulated in automated tests. The local partner sign-in, admin approval and RapidMart acceptance were also observed during the walkthrough.

For a repeat demo, use a fresh shift. An accepted application has no pending decision buttons. The [test command](../README.md#verify-the-release) does not require resetting the working database.

## Remaining work and scope

| Priority | Work | Completion check |
| --- | --- | --- |
| Before the next demonstration | Exercise a new business registration with a different Gmail account, admin approval and a new shift. Check browser GPS allow and deny behavior, map tiles and an optional route on the presentation device. | Record the result without credentials, documents or exact home coordinates. |
| Before a public deployment | Protect document storage, define retention and deletion, review session and recovery controls, and test backup restoration and concurrent access. | Keep the current build local with sample documents until these checks are complete. |
| Proposed next phase | Decide whether to migrate Streamlit screens to Next.js and expose Python services through FastAPI. Preserve the existing SQLite records, model pipelines, role checks and review behavior. | Agree on migration scope before implementing. No Next.js frontend or FastAPI service ships in this build. |
| AI improvements | Reduce false alarms and improve range estimates by shift type. | Evaluate on a new time period, track missed losses and compare coverage across groups. |

Continuous courier tracking, permanent company membership, automatic government verification, SMS OTP, payments and real dispatch are outside the current simplified workflow. The two maps are planning tools. Registration captures one location and does not start ongoing tracking.
