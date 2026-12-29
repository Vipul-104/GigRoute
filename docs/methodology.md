# How GigRoute evaluates shifts and supply

For the deployed estimates, see [earnings and staffing experiments](intelligence/README.md). The following sections document the original baselines.

## Original earnings model

The model estimates net earnings before the fixed shift payment. The target is completed deliveries × rate plus earned incentives minus fuel and other expenses. Add the known fixed payment once at inference. Historical outcomes supply labels only.

The nine inputs are company, area, shift length, delivery rate, expected orders per hour, advertised bonus, average delivery distance, partner fuel cost per kilometre and weekday. They are available before a shift. The bonus threshold is absent, limiting bonus prediction.

We fit encoders using only earlier observations and compare models on three advancing ten-day windows. Random Forest with 80 trees won on validation MAE (₹112.92 versus ₹115.21 for linear regression). On 1,996 held-out shifts the forest had MAE ₹112.91, RMSE ₹150.30 and R² 0.596. MAE measures typical absolute error in rupees. RMSE gives larger misses more weight. R² compares squared error to a constant mean prediction.

**Important limitation.** The model missed 40 of 42 negative outcomes before fixed pay. A positive estimate is weak evidence against a possible loss. Compare offers cautiously, especially when estimates are close. See [evaluation](day4/README.md) and [test metrics](day4/test_metrics.csv).

## Workforce by area, date and shift

The 90-day history covers ten areas and three shifts. The first seven days provide context. Each forecast uses calendar fields, area, shift, the last registered count and the prior seven days of availability counts and rates. The forecast day is excluded. Clip estimates to the registered population and round for staffing.

The 100-tree forest beat the seven-day mean on validation. Two evaluations answer different questions.

| Evaluation | Rows | Forest MAE in partners | Seven-day baseline MAE |
| --- | ---: | ---: | ---: |
| Daily refresh with observed history | 540 | 2.99 | 3.16 |
| Fixed 14-day forecast | 420 | 3.04 | 3.17 |

Use the fixed horizon result when explaining the dashboard. A shortage is the positive difference between concurrent demand and forecast supply. Shared supply must not be counted separately for each warehouse. See [workforce methodology](day5/README.md) and [metrics](day5/metrics.csv).

## Ranking

The ranking is a deterministic weighted score. Estimated earnings contribute 40%, location 25%, preferred shift 20% and incentive 15%. Eligibility is checked first. The score is neither an acceptance probability nor a learned measure of partner satisfaction. [Ranking evaluation](day6/README.md) covers behavior on synthetic profiles.

## Reproduction

Run these commands in a separate working copy after installing requirements. They regenerate derived artifacts and replace model files. Preserve the release copy for comparison.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.prepare
.\.venv\Scripts\python.exe -m gigroute.train_earnings
.\.venv\Scripts\python.exe -m gigroute.train_workforce
.\.venv\Scripts\python.exe -m gigroute.evaluate_recommendations
~~~

The simulation date is fixed. Chronological validation approximates future use within the synthetic network. The results do not establish performance for real workers, new cities or unfamiliar companies.
