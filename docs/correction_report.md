# GigRoute synthetic data correction report

Use the six files in data/processed for EDA. They come from the final Downloads
package. The older data/raw release has different identifiers and must stay
separate. This report supersedes the original package's distribution summary.

| Check | Original final package | Corrected |
|---|---:|---:|
| Mean deliveries per shift | 6.58 | 13.88 |
| Shifts matching floor(1.4 × hours) | 9,491 | 206 |
| Bonuses earned out of 8,861 offers | 576 | 7,043 |
| Registered partners per area | 50 | 43–60 |
| Different preferred and home areas | 154 | 169 |
| Historical shifts outside home area | 0 | 757 |
| Preferred areas with no reachable site, allowing 50 m in original screening | 16 | 0 |

All 15,228 rows retain their IDs and relationships. Companies, warehouses
and opportunities are byte-identical to the final package. No new columns.

## Simulation choices

- Seed 42 sets the size of six transfers between nearby areas. This changes
  38 synthetic homes and updates consented coordinates. Both original work
  sites must remain within the worker's limit. These are simulated population
  differences, not measured neighborhood densities. All past worker assignments
  remain unchanged. Cross-area shifts result from the revised home profiles.
- A preferred area needs at least one reachable site. Geopy uses straight-line
  geodesic distance from permitted coordinates or the home area center for the
  157 profiles withholding coordinates. Road travel may exceed these estimates.
- Draw order demand from a Poisson distribution with mean hours × estimated
  orders per hour. Each order consumes travel time and handling time. Simulated
  speed varies by vehicle and shift conditions. Experience reduces handling
  time. Stop when demand or time runs out. The previous ceiling is gone.
  Recompute distance, bonus, gross, fuel, net and total net. Other expenses
  stay fixed. Currency uses decimal half-up rounding. These synthetic rates
  have not been calibrated against real deliveries.
- Workforce counts include assigned workers once in their home area, then
  simulate additional availability by shift, weekend and shift preference.
  Registered counts vary across areas but remain fixed over the 90 days.
  Do not infer temporal registration trends from this cohort.

## Validation and reproduction

Two independent runs matched byte for byte. Reloaded output passed ID,
privacy, site distance, ownership, vacancy, assignment, payment and workforce
checks. Historical outcomes and current availability are excluded from
pre-shift earnings inputs. Use only prior workforce counts for lag features.
No model has been trained or evaluated.

Run in PowerShell from C:\GigRoute using the unmodified extracted package.
The first command pair rebuilds processed CSVs. The last command only checks.

~~~powershell
$source = "$HOME\Downloads\GigRoute_complete_synthetic_data\GigRoute_final_synthetic_data\data"
.\.venv\Scripts\python.exe -m gigroute.correct $source
.\.venv\Scripts\python.exe -m gigroute.verify_corrections $source
~~~
