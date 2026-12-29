# Day 5 | Simulated workforce forecasts

Use the [executed notebook](../../notebooks/03_workforce.ipynb), [training module](../../gigroute/train_workforce.py) and [forecast API](../../gigroute/workforce_prediction.py). All inputs and outputs are synthetic.

## 5.1–5.2 Prediction and timing

One row describes available partners in a home area for a shift on a Pune date. The forecast origin is the start of a day. Supply uses the last observed registered count, assumed known and stable. The eight predictors are area, shift, weekday, month, weekend flag, registered count, prior mean count and prior mean rate. Day 3 one-hot encoding expands them to 25 numeric columns.

The prior mean averages the seven preceding counts for this area and shift. The prior rate averages the seven daily ratios available / registered. Do not include the forecast day. The complete grid covers 90 days and 30 area-shift pairs. Seven initial days provide context, leaving 2,490 rows. Predictions are bounded by registered population. Score fractional estimates and round half up only for staffing calculations.

## 5.3–5.5 Comparison design

The baseline predicts the prior mean count directly. The Random Forest averages 100 regression trees, depth at most 10, at least 20 samples in a leaf, one CPU worker and seed 42. Trees can learn interactions such as weekend evening effects. The larger leaves smooth noisy counts. No broad parameter search was run.

For [validation](validation.csv), fit preprocessing and trees on 1,050, 1,350 and 1,650 earlier rows. Each subsequent ten-day window contributes 300 validation rows, starting 10, 20 and 30 November 2026. Mean MAE was 3.221 for the baseline and 3.087 for the forest. The forest won each window. Fit the saved pipeline on 1,950 rows through 9 December. Training MAE was 2.880.

## 5.6 Holdout

MAE averages absolute errors in workers. RMSE takes the square root of mean squared error, penalizing large misses more. The [metrics](metrics.csv) compare identical horizons within each mode.

| Test | Rows | Baseline MAE / RMSE | Forest MAE / RMSE |
|---|---:|---:|---:|
| [Daily](daily.csv), 10–27 December | 540 | 3.162 / 4.073 | 2.991 / 3.805 |
| [Fixed origin](fixed_14d.csv), 10–23 December | 420 | 3.167 / 4.087 | 3.041 / 3.905 |

Daily inputs update after each observed day. The multi-day test uses only the seven days before 10 December. Both models freeze their historical inputs, while forest calendar inputs advance. These tests overlap. The 90th percentile of daily absolute error was 6.43. Evening MAE was 3.10 versus 2.97 morning and 2.90 afternoon.

## 5.7 Potential gaps

Aggregate selected listings once per date, area and shift. Compute max(0, demand minus rounded supply). The [historical comparison](gap_check.csv) uses total required staff and compares with simulated local availability across 311 slots with demand. 27 true alerts, 9 missed gaps, 11 false alerts and 264 correct negatives give 75% recall and 71.1% precision. These compare supply proxies, not actual unfilled jobs.

The [14-day forecast](forecast.csv) covers all 420 combinations from 28 December 2026 through 10 January 2027. [Published demand](published_demand.csv) groups 160 published listings into 146 slots, 16 with positive gaps. Karve Nagar afternoon on 28 December has 38 required across two postings versus 25 forecast, a gap of 13. The API accepts available_vacancies as a separate demand scenario. Filter by status, scope and dates before calling. Never add independent warehouse supply counts for overlapping pools.

## 5.8 Interpretation

[Permutation importance](importance.csv) measures mean increase in MAE over five shuffles on the last validation window. Prior count leads (+1.46), followed by shift (+0.17) and prior rate (+0.05). The two lagged measures share information. Month showed zero gain here. Only three months of history are represented and January is outside training. The month number cannot establish annual seasonality.

## 5.9 Reproduction and limits

From C:\GigRoute after the Day 3 build, run the following PowerShell commands. Training replaces the Day 5 outputs.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.train_workforce
.\.venv\Scripts\python.exe -m unittest discover -s tests
~~~

The [Joblib pipeline](../../models/workforce.joblib) contains the fitted encoder and forest. Load only trusted artifacts. The model stays fitted through 9 December for reproducibility. Forecast inputs may include later observations known at issue time. The [tests](../../tests/test_workforce_model.py) cover frozen history, missing dates, model reload, saved scores and shared supply.

The simulation includes assigned workers in historical supply and keeps registrations fixed by area. Full-history EDA preceded modeling. Forecasts do not account for actual commuting, consented radius searches, eligibility or company commitments. Do not treat them as guaranteed coverage or evidence of real-world accuracy.
