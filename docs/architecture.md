# Architecture and data flow

GigRoute runs as one Streamlit process. A single application and a local SQLite file keep the demo practical on an 8 GB laptop. Python modules separate rendering, authorization, database writes and model inference.

~~~mermaid
flowchart TD
    CSV[Processed synthetic CSVs] -->|First start| DB[(SQLite)]
    CSV --> F[Time-ordered features]
    F --> T[Training and validation]
    T --> M[Saved Joblib pipelines]
    B[Browser] --> A[app.py and auth.py]
    A -->|Sign in| ID[Google OpenID Connect]
    A --> V[Registration and evidence]
    V --> DB
    A --> P[Partner dashboard]
    A --> C[Company dashboard]
    A --> D[Admin dashboard]
    P --> R[Catalog and ranking]
    M --> R
    M --> W[Workforce forecast]
    CSV --> W
    C --> W
    C --> S[Supply map]
    W --> S
    D -->|Review demo applications| C
    R --> DB
    P --> DB
    C --> DB
    D --> DB
    P --> G[Trip map]
    G -->|Explicit request| O[OSRM]
~~~

## Walk through one application

1. app.py resolves Google identities by subject or reads a local password session. verification.py checks issuer, Gmail verification and expiry. auth.py checks role, active status and registration approval. Password dialogs open a connection on the submitting thread. See [accounts](day7_accounts.md).
2. company.py links an opportunity to an owned warehouse in the same area. The composite foreign key in [schema.sql](../database/schema.sql) enforces that relationship.
3. partner.py builds the eligible catalog from SQLite. recommendation.py uses availability, location consent and geodesic travel limits before scoring candidates. Prior applications and overlaps with accepted work are excluded.
4. Applying rechecks the saved profile and listing eligibility. A unique key prevents duplicate applications. Company acceptance checks overlap, suspension and capacity inside a write transaction. The last vacancy fills the listing and rejects remaining pending applications.
5. admin.py can suspend an account or close a published listing. These operations preserve history. Registration status and account activity remain independent.
6. The partner map previews a manual or temporary browser origin. Company maps display aggregate counts and area forecasts. Browser readings are separate from persisted simulated points. The [map guide](day10_maps.md) explains third-party requests.

## Storage and delegated access

The base [schema](../database/schema.sql) holds nine tables. [Verification](../database/verification.sql) adds Google identity, registration coordinates, documents and partner status. Company decisions stay in companies.registration_status. [Database initialization](../gigroute/database.py) adds demo_companies in version 3 and upgrades earlier installations transactionally. Existing records are retained.

[Demo access](../gigroute/demo_companies.py) associates each enabled imported company with a local login and optionally an approved manager. A workspace carries the acting user ID and selected company ID. Company services recheck access when resolving ownership, including inside write transactions. Removing a delegation preserves the original business and the separate demo account.

## Operational trade-offs

SQLite serializes writes. BEGIN IMMEDIATE reserves the write transaction before capacity checks, reducing the chance that two reviewers allocate the same vacancy. Keep one writable database on one machine for this demo. Training is offline. New applications update SQLite immediately but do not retrain either model.

The forecast uses processed historical counts. Nearby availability is computed from current database profiles. A forecast for an entire area and the current number within a warehouse radius have different populations and time horizons.

## Integrated dashboards

Partner Overview combines daily reported and estimated take-home with the top eligible marketplace match. The per-shift minimum filters matches when possible. The chart uses the current fuel rate for unreported accepted shifts, while earnings trends use reported days only. Area volumes describe all companies.

Company Overview compares seven days of local supply, [estimated staffing need](demand.md), and the signed-in company's published requirements for a selected warehouse area and shift. Several warehouses in one area share a single supply forecast.

Admin → Model performance reads simulated pay and supply holdout results from `docs/intelligence/evaluation.csv` and delivery error from the demand model. Supply and demand lack new observed outcomes. For ongoing pay monitoring, database version 4 adds `pay_forecasts` keyed by application ID. A new application saves its model name and estimated take-home before commuting in the same transaction. No estimates are backfilled. Accepted shifts with self-reports contribute to daily mean absolute error and signed bias (estimate minus report) per model name. A model name may span several retraining runs. Self-selection and changed shift terms can influence the results.
