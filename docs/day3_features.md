# GigRoute | Day 3 feature engineering

Use the corrected simulated files in data/processed. From the project root run
the following PowerShell commands to rebuild the derived files and run checks.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.prepare
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
~~~

## 3.1 Earnings

[Code](../gigroute/earnings_features.py) selects company, area, scheduled hours,
unit pay, forecast orders/hour, offered bonus, estimated distance, cost/km
and weekday. It matches each shift to a historical listing and partner rate.

The net_earnings target equals completed deliveries times unit pay plus earned
bonus minus fuel and other expenses. Recalculate fuel from actual km rounded
to paise after multiplying by cost/km. Retain the 220 negative labels.
These outcomes stay outside X. Add fixed pay once after prediction to
estimate take-home. Observed take-home includes 42 losses.

## 3.2 Workforce

[Code](../gigroute/workforce_features.py) checks the complete grid before
sorting by date and grouping by area and shift. Use area, shift, weekday,
month, weekend, registered count and two historical means. For date t average
the counts from t-7 through t-1. Separately average each day's ratio of
available to registered over the same window. For Baner Afternoon on October 6
the features were 22.57 and 0.4907. The observed label was 18. The first 210
rows supply history only. Never fill them with future observations.

## 3.3 Encoding

[Pipeline](../gigroute/prepare.py) fits each OneHotEncoder only after splitting.
Each category has a binary indicator. This avoids imposing numerical order.
Earnings uses 8 company, 10 area and 7 weekday indicators plus 6 numbers.
Workforce uses 10 area, 3 shift and 7 weekday indicators plus 5 numeric or
binary fields. Month is numeric for this short period. Unknown categories
map to all zeros in their group. With full indicators and an intercept,
individual linear coefficients are not uniquely interpretable.

## 3.4 Chronological splits

| Task | Training dates 2026 | Rows | Test dates | Rows | Width |
|---|---|---:|---|---:|---:|
| Earnings | Sep 29 to Dec 9 | 8004 | Dec 10 to 27 | 1996 | 31 |
| Workforce | Oct 6 to Dec 9 | 1950 | Dec 10 to 27 | 540 | 25 |

Keep whole dates together and refit preprocessing inside each training-only
validation fold. Reserve the final 18 dates for evaluation. Earlier EDA saw
all dates. This measures later simulated shifts in a known network.
Workforce testing is one day ahead. Earlier test outcomes become available
only after observation. For forecasts issued together freeze history at
the forecast origin. Registration varies by area only. Annual seasonality
and performance on real workers remain unknown.

## 3.5 Validation

[Tests](../tests/test_preparation.py) check all 2490 windows independently,
perturb later outcomes, reject gaps and compare saved matrices to reloaded
and freshly fitted encoders. All 12 tests passed including earlier suites.

## 3.6 Output guide

In data/processed/features, earnings.csv and workforce.csv hold unencoded
features with audit fields and targets. The earnings and workforce folders
each contain paired train and test files for X (predictors), y (target)
and audit (keys, dates and simulation flag). Keep their row order aligned.
Only X enters the estimator. Reuse each trusted local encoder.joblib at
inference. These are preprocessing objects. Predictive training starts on Day 4.

Interview exercise: Why would a random split put workers from one listing
on both sides? Why must rolling features exclude today even with a date split?
