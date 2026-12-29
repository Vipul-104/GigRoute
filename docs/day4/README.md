# GigRoute | Day 4 earnings prediction

**Use for simulated comparisons only.** The model missed 40 of 42 negative pre-fixed-pay outcomes in the test period. A positive point estimate cannot establish that a shift will be profitable. No guaranteed payment or calibrated uncertainty interval is provided.

## 4.1 Prediction question
One row is a partner working one shift. Learn net INR before fixed pay from nine pre-shift fields. The training label is completed deliveries times unit pay plus earned bonus minus fuel and other expenses. Add the known fixed payment once after prediction. Actual delivery volume, earned bonus, distances travelled and expenses stay out of X. The advertised bonus threshold is outside the agreed nine inputs, limiting how well bonuses can be predicted.

## 4.2 Linear Regression
The baseline predicts an intercept plus a weighted sum of the 31 encoded inputs. Least squares chooses weights that minimize the sum of squared residuals. For example, an additive fit assigns the same unit-rate slope to all durations. A higher rate can be worth more on shifts with more deliveries. The full indicator groups and intercept are redundant, so avoid interpreting individual dummy coefficients as unique effects.

## 4.3 Evaluation
For error e = prediction minus observed net, MAE averages |e| and RMSE takes the square root of the mean of e squared. Both are in INR. R² = 1 − sum(e²) / sum((actual − mean actual)²). It measures improvement in squared error over the evaluation-set mean. It is not a percentage of predictions correct.

## 4.4–4.6 Validation and selection
A tree splits data by feature thresholds and predicts a leaf mean. Random Forest averages 80 trees trained on bootstrap samples. Depth 12 and a minimum of six observations per leaf limit complexity. Seed 42 and one CPU worker keep the run repeatable and memory use modest.

Use [training code](../../gigroute/train_earnings.py) with Day 3 unencoded features and the same chronological IDs. Refit the encoder on earlier dates for every fold. The three ten-day validation periods start on 10 November, 20 November and 30 November 2026. Training expands from 4,664 to 5,780 to 6,892 observations. Select lowest unweighted mean validation MAE before evaluation on the December holdout.

| Model | Fit MAE | Validation MAE | Validation RMSE | Validation R² |
|---|---:|---:|---:|---:|
| Linear Regression | 113.40 | 115.21 | 155.27 | 0.590 |
| Random Forest | 82.08 | 112.92 | 152.21 | 0.606 |

The forest won by INR 2.30 on average, a modest gain. The INR 30.83 fit-to-validation gap suggests overfitting. See [fold results](validation.csv). No further parameter search was performed.

## 4.7 Interpretation and errors
The [permutation results](importance.csv) measure the increase in last-window MAE when independently shuffling one raw column five times. Unit pay (+49.48 INR), offered incentive (+48.18) and estimated delivery distance (+46.13) mattered most. Importance measures model dependence, not causality. Small or negative effects in one window do not justify removing a field.

After selection, refit on 8,004 rows through 9 December. The [test metrics](test_metrics.csv) use 1,996 shifts from 10–27 December 2026. MAE was 112.91 INR, RMSE 150.30 INR and R² 0.596. The median absolute miss was 88.51 INR and the 90th percentile was 243.57 INR. Mean signed error was −2.37 INR. Small aggregate bias concealed overprediction on four-hour shifts (+27.32) and underprediction on six-hour shifts (−28.63). See [group errors](errors.csv) and [row-level diagnostics](test_predictions.csv).

Only three test predictions were below zero before fixed pay, of which two matched actual negative outcomes. The 42 negative test targets refer to net before fixed pay. The 42 negative take-home observations in Day 2 refer to a different measure over all 10,000 shifts. Earlier EDA examined all dates. These results describe later synthetic shifts in the same network. They do not establish real Pune performance or reliability for new companies.

## 4.8–4.9 Deployment boundary and verification
The [saved pipeline](../../models/earnings.joblib) bundles preprocessing and the selected regressor. Pass unencoded listings to [estimate](../../gigroute/earnings_prediction.py) with one partner's operating rate. Load only trusted local Joblib files. Apply marketplace eligibility and Published filters separately. The smoke test covered all 200 upcoming rows, including closed and filled examples.

From C:\GigRoute in PowerShell, the following commands reproduce training and run the [tests](../../tests/test_earnings_model.py). Retraining replaces the Day 4 model and metrics. Do not tune against the reported test results.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.train_earnings
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

**Interview takeaway:** Compare models on identical forward-looking validation windows. Inspect both the average error and the consequences of specific mistakes. Here, optimistic estimates on loss-making shifts matter even when overall bias is small.
