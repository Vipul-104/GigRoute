# Day 11 · Administration and integrated testing

## Access

From the project root, use `.venv\Scripts\python.exe -m gigroute.auth` only for the first administrator. Enter the email and a private 15–128 character password at the prompts. The command refuses a second bootstrap. Choose **Admin sign in**. See [local password recovery](../README.md#returning-users-and-recovery) if needed. Public registration cannot create administrators.

## Dashboard walkthrough

1. **Registrations** shows pending partners and businesses. Review the address and GPS reading together with vehicle evidence or GSTIN. Approve or reject once. New users need approval before accessing the dashboard.
2. **Companies** and **Partners** include synthetic imports for context. Only registered accounts can be suspended or restored. Verify the user ID before acting. Registration approval and login access are separate.
3. **Opportunities** accepts status filters and an exact company or opportunity ID. Review the selected shift and confirm before closing. Closure permanently removes vacancies and rejects pending applications in the same transaction. Accepted work is preserved.
4. **Applications** supports the same ID filters and shows decisions across companies. The owning company handles applicant decisions.
5. **Demo companies** supports direct review of pending partner applications, separate passwords and delegation to approved businesses. See [demo access](../README.md#demo-company-access).
6. **Analytics** groups published vacancies by area and application counts by decision. Published totals reflect listing status even when suspension temporarily hides a company's offers from partners.

## Suspension behavior

The next authorization check blocks a suspended account. A suspended partner is omitted from nearby supply and cannot be newly accepted. A suspended company's listings disappear from partner search. Suspension preserves availability settings, pending applications and accepted work. Restoring access can make previous availability and open listings visible again. No account or historical listing is deleted.

## Verification

Run `.venv\Scripts\python.exe -B -m unittest discover -s tests`. The admin tests use temporary SQLite databases. They exercise role boundaries, registration-linked accounts, restoration, suspended applicant handling, filters, confirmed closure, persistence and foreign keys. Existing tests cover registration, approvals, company and partner operations, model inference, ranking, distances and map fallbacks. Streamlit AppTest runs the application without a physical browser. No production load or real-device GPS test is implied.

