# GigRoute synthetic data dictionary · Day 1.3

Every listing, location, payment and workforce statistic is simulated. The ranges
below are design choices for this exercise, not measured Pune market rates.
The six files in data/raw are inputs for analysis. For the current runtime database and its two later tables, see
[architecture and storage](architecture.md#storage-and-delegated-access).

## How to read the tables

The first three schemas describe imported headers in source order. Remaining
sections are design proposals pending inspection. Keep original CSVs unchanged.
Add is_simulated (integer 1) during processing and label displays Simulated.
Amounts use INR, distances use km and coordinates use decimal degrees.
See [import notes](import.md) for checks and limitations.

A primary key (PK) uniquely identifies a row. A foreign key (FK) must match a
parent PK. Preserve prefixed IDs as text across joins. Never infer
relationships from row positions. A warehouse determines its company and area,
so a listing only needs its warehouse ID.

~~~mermaid
erDiagram
    companies ||--|{ warehouses : operates
    warehouses ||--|{ opportunities : hosts
    opportunities ||--o{ historical_earnings : generates
    delivery_partners ||--o{ historical_earnings : records
    workforce_history {
        date work_date PK
        string area PK
        string shift PK
    }
~~~

Workforce history aggregates an area, not a warehouse. Match it to a listing
by warehouse area, work date and shift for retrospective analysis only.
Two warehouses in one area share the count. Never sum it twice.

## Shared conventions

- Area is one of Kothrud, Karve Nagar, Deccan, Baner, Wakad, Hinjewadi,
  Viman Nagar, Hadapsar, Shivajinagar, Kharadi. Step 1.4 defines centers.
- Shift windows in Pune local time are Morning 06–12, Afternoon 12–18 and
  Evening 18–24. Work starts at the window start and lasts 4, 5 or 6 hours.
- Dates use YYYY-MM-DD. Let D be the fixed simulated demo date 2026-12-28.
  History covers D−90 through D−1. Open listings cover D through D+6. Use
  this demo clock consistently when displaying the seed data.
- Seed 42 applies to future experiments. The source generation seed is unknown.

## companies.csv (8)

One fictional employer per row.

| Column | Type | Rule and purpose |
|---|---|---|
| company_id | text | PK, employer identifier such as C001 |
| company_name | text | Unique fictional name |
| company_type | text | Grocery, Food or Courier |
| registration_status | text | Approved or Pending, for admin review |
| created_date | date | Registration date YYYY-MM-DD |

## warehouses.csv (20)

One pickup site per row. Assign two sites per area and at least one per company.

| Column | Type | Rule and purpose |
|---|---|---|
| warehouse_id | text | PK, pickup site identifier |
| company_id | text | FK companies.company_id, site owner |
| warehouse_name | text | Unique site label, 1–80 characters |
| area | text | Area, used for matching and forecasts |
| latitude | decimal | 18.35–18.75 degrees north, pickup location |
| longitude | decimal | 73.60–74.10 degrees east, pickup location |
| required_radius_km | integer | Default workforce search radius, 3, 5, 8 or 10 |

Flag sites beyond 2 km from the reference center for review, independent of the search radius.

## delivery_partners.csv (500)

One fictional profile at D. Use one primary preference per category for seed
data. A profile's current availability does not describe past shifts.

| Column | Type | Rule and purpose |
|---|---|---|
| partner_id | text | PK, worker identifier such as P0001 |
| partner_name | text | Simulated display alias |
| home_area | text | Registration area, previously called base_area |
| latitude | decimal | Synthetic latitude, subject to consent |
| longitude | decimal | Synthetic longitude, subject to consent |
| vehicle_type | text | Motorcycle, Scooter, Electric scooter or Bicycle |
| preferred_shift | text | Morning, Afternoon or Evening |
| minimum_expected_earnings | integer | 400 to 800 INR, gross vs net unspecified |
| maximum_travel_distance_km | integer | Commute limit, 3, 5, 8, 10 or 12 |
| experience_months | integer | 0 to 72 months observed |
| available_now | boolean | Current availability, True or False |
| location_consent | boolean | Permission to use coordinates, True or False |
| preferred_working_area | text | Preferred work destination |

## opportunities.csv (2,000)

One posting per warehouse, date and shift combination, unique across the file.
Sample 1,800 completed and 200 open slots without replacement from the two
date windows. Include every site and shift in both windows.

| Column | Type | Rule and purpose |
|---|---|---|
| opportunity_id | text | PK, listing identifier |
| warehouse_id | text | FK warehouses.warehouse_id, pickup site |
| work_date | date | History for Completed, demo week for Open |
| shift | text | Shift, determines start time |
| duration_hours | integer | 4–6, scheduled time |
| pay_per_delivery_inr | decimal | 20–80, quoted unit pay |
| shift_pay_inr | decimal | 0–300, fixed additional pay for working the shift |
| incentive_inr | decimal | 0–400, potential bonus |
| bonus_threshold | integer | 0 if no bonus, otherwise 5–24 deliveries to qualify |
| estimated_orders_per_hour | decimal | 1–5, forecast workload per worker |
| estimated_km_per_delivery | decimal | 1–8, forecast delivery distance |
| required_partners | integer | 6–25, total staffing demand |
| vacancies | integer | 1 through required_partners if Open, 0 if closed to applications |
| status | text | Open or Completed, controls marketplace visibility |

Vary rates by employer and workload by area, weekday and shift with bounded
random variation. Vacancies measure remaining openings. A completed listing
can have fewer recorded workers than its demand. Its vacancies are closed.

## historical_earnings.csv (10,000)

One simulated worker outcome per completed listing and partner pair. Assign
six workers to 1,000 completed listings and five to 800. Favor compatible
preferences. Sample without replacement within each date and shift so a
partner never works simultaneous listings. Even 20 sites × 6 uses only 120
of 500 profiles per window. Keep pay terms and vehicle costs fixed in history.

| Column | Type | Rule and purpose |
|---|---|---|
| earnings_id | text | PK, outcome identifier |
| opportunity_id | text | FK opportunities.opportunity_id, Completed only |
| partner_id | text | FK delivery_partners.partner_id, worker |
| completed_deliveries | integer | 0–40, realized volume |
| actual_delivery_km | decimal | 0 if no deliveries, otherwise 0.50–12 per completed delivery summed across the shift |
| incentive_earned_inr | decimal | Quoted bonus if threshold met, otherwise 0 |
| other_expenses_inr | decimal | 0–150, incidental costs excluding fuel |

Draw volume around duration × estimated orders/hour with random variation.
Vary realized distance around the quoted estimate. These are simulated outcomes,
separate from future partner self-reports. On Day 3 derive the following fields
after joining offer terms and partner costs. Round money to paise, half up.

~~~text
gross_inr = completed_deliveries × pay_per_delivery_inr + incentive_earned_inr
fuel_inr = round(actual_delivery_km × fuel_inr_per_km, 2)
net_inr = gross_inr − fuel_inr − other_expenses_inr
total_net_inr = net_inr + shift_pay_inr
~~~

Keep the specified model target net_inr. Add the known fixed shift payment
once to the prediction for comparison if minimum_expected_earnings is net. For example, 15 × ₹40
plus ₹100 earned bonus gives ₹700 gross. Subtract ₹90 fuel and ₹30 expenses
to get ₹580 net, then add ₹50 fixed pay for ₹630 total. Retain losses.
Delivery kilometers exclude commuting. Show commute estimates separately.

## workforce_history.csv (2,700)

One pre-shift snapshot per date, area and shift. Together these three columns
form the composite PK. Include every combination of 90 days × 10 areas × 3 shifts.

| Column | Type | Rule and purpose |
|---|---|---|
| work_date | date | PK part, historical day |
| area | text | PK part, registration area |
| shift | text | PK part, observed window |
| registered_count | integer | 1–500, count of profiles with this home_area, fixed cohort |
| available_count | integer | 0 through registered_count, available before assignment |

Make availability probability vary by area, shift, day of week and a small
daily fluctuation. Draw a binomial count with that probability and registered
count as the number of trials. This bounds supply naturally. These independent
aggregate snapshots describe local supply, not an attendance ledger. Workers
can travel between areas. Compare demand and supply on the same area and shift
basis. Estimated shortfall = max(0, required count − predicted available count).
Avoid counting the same local supply separately for concurrent listings.

## Day 3 feature and evaluation plan

- Earnings inputs are company (categorical), area, duration, quoted unit pay,
  estimated orders/hour, offered incentive, estimated km/delivery, fuel rate
  and weekday. Exclude actual outcomes, earned bonus, identifiers, status,
  vacancies and calculated earnings. The bonus threshold determines realized
  pay but is outside the initial nine-feature specification.
- Workforce target is available_count. Use area, weekday, shift, month,
  weekend flag (Saturday or Sunday), registered_count and two prior statistics.
  For each area and shift sorted by date, take the preceding seven observations'
  mean available count and mean available/registered ratio. Shift by one row
  before rolling. Require seven past rows and exclude warm-up rows from fitting.
  For future dates freeze history at the forecast origin.
- Hold out the latest 18 historical dates for testing, keeping entire dates
  together. Choose models on earlier training/validation dates. Fit encoders
  only on training rows. Evaluate workforce one day ahead using only observations
  known before that day. Report multi-day results separately if evaluated.
- Ranking uses predicted total net, commute, area and shift preferences,
  minimum net, offered bonus and availability. Scale components to 0–100
  and apply 0.40E + 0.25L + 0.20T + 0.15I. This rule needs no training label.

## Checks to run on generated CSVs in Step 1.10

Validate exact headers, types, row counts, simulation flags, no blanks, PK and
business-key uniqueness, FK membership, ranges, geographic distances, complete
snapshot grid, no overlapping assignments, capacity and payout rules. Joining
earnings to the four parent files must preserve 10,000 rows. Compare file bytes
across two runs in the same environment to check reproducibility.
