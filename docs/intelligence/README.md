# Earnings and staffing experiments · 29 December 2026

The app runs on synthetic Pune data. All results here reuse previously evaluated time periods. They are comparisons on this dataset. A new time period is needed to establish whether improvements generalize.

## Results

| Measure | Previous | Deployed |
| --- | ---: | ---: |
| Earnings mean absolute error, 1,996 shifts | ₹112.91 | ₹110.99 |
| Earnings root mean squared error | ₹150.30 | ₹150.22 |
| Mean absolute error on 42 losses before fixed pay | ₹233.16 | ₹226.10 |
| Negative point predictions among those 42 losses | 2 | 5 |
| Fixed 14-day supply MAE, 420 area/shift observations | 3.041 | 3.041 |

The earnings MAE fell by about 1.7%. The modest change in RMSE and high errors on losses limit how much confidence to put in an individual forecast.

[Validation folds](validation.csv) · [Comparison metrics](evaluation.csv) · [Unseen companies](unseen_companies.csv)

## Earnings

The new ridge regression uses only pre-shift fields. Features include expected orders, margin after delivery fuel, expected margin and distance from the bonus threshold. A smooth bonus feature uses an assumed three-order spread around the advertised threshold. Its value is a model input, never an entitlement. The target excludes fixed pay. The app adds fixed pay exactly once. The separate pickup calculation subtracts one-way travel cost once.

We compared the original forest and regularized linear regression on three successive ten-day windows with expanding training history. The ridge model had lower average validation MAE and won two windows. The later 1,996 shifts were used for comparison. Retraining without each evaluated company in turn yielded ₹111.31 weighted mean absolute error across those shifts. New businesses and terms outside observed ranges carry a caution in the UI.

## Ranges and losses

We collect actual minus predicted values on validation windows. Adding the 10th and 90th percentiles of those pooled errors produces a typical range. The pay interval spans roughly ₹349 and covered 79.8% of evaluated shifts. This is aggregate coverage. Each shift gets the same error offsets, so a particular company, vehicle or shift can have different coverage.

A warning appears when at least 10% of historical validation errors would make estimated take-home negative after fixed pay. Of the 12 shifts that actually lost money after fixed pay, 8 triggered the warning. Of 92 warnings, 84 were false alarms. A warning invites a cost check and never prevents an application. The trip map separately checks whether the lower bound falls below the estimated one-way pickup cost.

## Staffing

Three nonoverlapping 14-day validation windows freeze the previous seven days of history at each origin. The ridge challenger uses area and shift combinations plus weekday and shift combinations. It won on average validation error, but its later 14-day MAE was 3.065 versus 3.041 for the existing forest. The dashboard keeps the forest. The comparison file calls the validation winner “selected” and the retained workforce model “deployed”.

Supply bounds use forest validation errors, round outward and stay between zero and the registered population. They covered 86.4% of the 420 later observations. For each date, shift and area, the map sums this company's published requirements once and subtracts either expected or lower-end supply. The calendar shows the opposite sign, supply minus requirements. A negative cell is a gap. Heat intensity reflects relative shortages among the visible areas. It is not a courier location, exact geographic boundary or estimate of confirmed attendance.

## Reproduce

From the project root in PowerShell, run the following with the existing processed data and original model files.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.train_intelligence
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
~~~

The first command rewrites the evaluation CSVs and dashboard bundles in `models/shift_pay.joblib` and `models/area_supply.joblib`. The original model files remain available for baseline comparisons. Restart Streamlit after retraining to refresh its model caches. No runtime registration documents or partner GPS readings enter training.
