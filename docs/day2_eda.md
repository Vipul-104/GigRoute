# GigRoute | Day 2 EDA report

All figures describe the simulated final package in data/processed. The older raw release has different identifiers. Reproduce these findings by running [01_eda.ipynb](../notebooks/01_eda.ipynb) from the Python 3.11 environment.

## Input quality

| Observation | Rows | Key |
|---|---:|---|
| Company | 8 | company_id |
| Warehouse | 20 | warehouse_id |
| Partner | 500 | partner_id |
| Listing | 2,000 | opportunity_id |
| Worker-shift | 10,000 | earning_record_id |
| Workforce snapshot | 2,700 | date, area, shift |

15,228 rows, no duplicate keys or unexpected missing values. All simulation flags are true. The 314 blank coordinates belong to 157 partners who declined sharing. Keep them masked. All 20 warehouses are within 2 km of the configured centers. All earnings linked to historical dates and all recorded payments reconciled. The 200 upcoming listings are excluded from training.

## Earnings

Median take-home including fixed pay was INR 520.44. The middle half ranged from INR 351.46 to 707.98. Median net before fixed pay was INR 366.25. Mean take-home rose from INR 462.10 for four hours to INR 622.95 for six, while mean hourly pay fell from INR 115.53 to 103.82. Evening led overall but only ranked first among six-hour shifts when stratified by duration.

Unit pay and offered incentive had the strongest positive Pearson correlations with net among the six numeric candidates (0.403 and 0.402). Estimated distance had r = -0.381. Numeric VIFs were below 1.013. These associations do not isolate causes. Retain the nine planned inputs for training-only assessment.

Keep the 84 high take-home IQR flags and 42 negative take-home shifts. Neither statistical screen identified any loss. In each loss, income covered fuel but did not cover other expenses as well. The largest outcome involved 39 deliveries in six hours. It reconciles but requires real-world calibration. Neither distance measure triggered either statistical screen.

## Workforce

All 90 dates from 29 September to 27 December 2026 contain all 30 area-shift combinations. Evening averages rose from 29.22 on weekdays to 31.54 on weekends. Mean supply ranged from 21.86 in Kharadi mornings to 35.79 in Hadapsar evenings. Four snapshots exceeded the pooled IQR upper fence of 43. All were within their area's registered population.

Summing requirements once per area-date-shift yielded 184 positive gaps among 1,525 slots with listings (12.1%). The largest gap was 25. The comparison uses total required workers and home-area supply. Commuters and eligibility affect actual coverage. It does not measure unfilled vacancies. Registered counts vary by area only. Roster construction includes assigned workers, so shortage estimates are simulation-specific.

## Day 3 decisions

- Use pre-shift offer terms, operating rate and weekday to estimate net before fixed pay. Add fixed pay once for take-home comparisons. Keep actual outcomes and IDs outside the feature matrix.
- Build separate seven-day lagged counts and rates by area and shift. Preserve original warm-up rows outside model inputs. Evaluate one day ahead using previously observed outcomes. Freeze history for forecasts issued together.
- Reserve 10 through 27 December 2026 for chronological testing. Fit transformations on earlier data. Full-period EDA has already seen these dates. The holdout evaluates future rows in this simulation and cannot establish real-world accuracy.
- Keep company, area, weekday and shift categorical. The fixed population and short period limit generalization. Test errors by subgroup during model evaluation. No models have been trained.
