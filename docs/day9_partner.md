# Day 9 | Partner dashboard

[Interface](../gigroute/partner_ui.py) · [Services](../gigroute/partner.py) · [Tests](../tests/test_partner.py)

## 9.1–9.3 Account, preferences and consent

Follow [account setup](day7_accounts.md) for local registration. The signed-in
user ID determines which partner owns each profile, application and report.
Overview shows availability, pending and accepted counts and total self-reported
take-home. Update area, rate, shift, distance, net target and experience
in Profile. Verified accounts retain their approved vehicle type. New profiles start unavailable with location sharing off.

Register with a name, address, one GPS reading, work preferences, vehicle type, age
and one photo. For a motor vehicle supply a licence number, licence image or PDF,
and registration number. Bicycles skip these fields. Each upload is limited to 5 MB.
Submit for review and refresh the decision after admin approval.

Save the Availability panel to persist changes. Explicit consent enables manual
entry of a simulated Pune point. Revocation deletes stored points. With no
permitted point the home area center supplies an approximate reference.
SQLite integer flags are converted to Booleans before calling the recommender.
This setting does not delete the separate registration GPS record. See [Trip map](day10_maps.md).

## 9.4–9.6 Marketplace and comparisons

The portal rebuilds the catalog from SQLite on each rerun. It uses the fixed
28 December 2026 demo clock. Only approved, active or seeded companies with
published upcoming vacancies are included. Previously applied listings and
overlaps with accepted shifts are excluded. Unavailable partners can browse.

When available, the partner can compare up to three reachable shifts. Straight-line
distance is checked against the travel limit. Filters narrow the displayed list
and preserve the original ranks. The deployed pay model uses the original Day 6 scoring weights.
Changing preferences causes the next marketplace run to recompute results.

- Minimum net is the partner's target.
- Predicted net comes from the historical simulation model.
- Estimated take-home adds fixed pay once. Advertised bonuses remain conditional.
- Illustrative fuel uses estimated hourly orders × hours × km per order × rate.
  This is a separate scenario. Never subtract it again from predicted net.

The [updated model](intelligence/README.md) averaged ₹110.99 absolute error on simulated shifts.
Error bars show how historical prediction errors could change pay. A warning
indicates possible losses. Check costs and terms before applying, especially for
new businesses. Estimates exclude the extra trip to pickup.

## 9.7 Application walkthrough

1. Choose a demo company such as RapidMart or an approved registered business.
   Use the [company portal](day8_company.md) to publish a nearby shift if needed.
2. Sign in as a partner in a separate session. Set the home area and radius,
   save availability, then choose Marketplace. Check **Only companies with a
   linked reviewer account**. Filter by company and area, for example RapidMart and Karve Nagar.
3. Select a shift. **Before you apply** compares expected take-home, hourly earnings,
   pickup distance and the target. Choose **Apply for this shift**. The transaction checks current eligibility again.
   Pending applications consume no vacancies. Withdrawals are final for that
   listing under the unique partner–opportunity constraint.
4. Review the application in the employer's Applications section. Refresh
   decisions in the partner portal. Acceptance reserves one vacancy.

## 9.8–9.9 Reporting and verification

The demo clock stays fixed. Confirm completion of an accepted simulated shift
in Earnings. The form records one self-report per accepted shift on its scheduled
date. The partner supplies deliveries, distance, earned incentive, actual fuel
or charging expenses and other expenses. The rate and fixed payment come from
the accepted listing. These figures are calculated from self-reports and
contract terms, not verified receipts. The chart sums take-home per shift date.
Orange bars show reported pay. Violet bars show estimates for accepted shifts
awaiting a report, using the current fuel rate. Reporting replaces the estimate
for that shift. Imported historical outcomes never enter personal totals.

In the isolated UI test, 12 × INR 35 + 50 earned bonus + 100 fixed pay − 60
fuel − 20 other expenses = INR 490 take-home. A separate test retains a loss
of INR 15. Tests use temporary databases and check identity isolation, consent,
withdrawal, repeated submissions, eligibility, conflicting schedules, changes
in ranking, account filtering and the two-portal workflow.

~~~powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_partner.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
~~~
