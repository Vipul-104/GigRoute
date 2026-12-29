# Delivery demand forecast

Open Company account → Demand forecast. Run `python -m gigroute.demand` from the project root to rebuild the daily area and shift grid in `data/processed/features/demand.csv` and the model and forecast in `models/delivery_volume.joblib`. The dashboard reads this snapshot.

## What the data supports

The simulated 29 September to 27 December 2026 history includes 10,000 earnings reports linked to all 1,800 historical opportunities. They record 138,767 completed deliveries. Only 1,525 of 2,700 area, shift and day combinations have reports. The other 1,175 have zero **recorded** deliveries. Missing reports can reflect missing listings or coverage. The data cannot measure unmet demand, cancellations or total incoming orders. Workforce snapshots measure availability separately.

## Evaluation

Every prediction uses area, shift, weekday, volume seven days earlier, and volume and reporting coverage over 28 days ending seven days earlier. This leaves the full forecast week unseen. Validation used 14–20 December after training on earlier eligible days.

| Method | Validation mean absolute error in deliveries |
|---|---:|
| 28-day mean | 46.66 |
| Ridge | 45.66 |
| Random forest | 45.17 |

After refitting through 20 December the selected random forest averaged 43.14 absolute error on 21–27 December. The improvement on validation is small. One test week gives limited evidence of generalisation. The final fit uses history through 27 December for 210 forecasts across 10 Pune areas, three shifts and seven days from 28 December.

## Staffing

Divide expected recorded deliveries by assumed deliveries per partner per shift and round up in each area. The default of 13 comes from the median report. Local shortfalls sum positive differences against area supply, without moving workers between areas. These market-wide estimates omit existing assignments and should be checked against confirmed orders and staffing before publishing opportunities.
