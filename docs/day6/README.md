# GigRoute | Day 6 recommendation engine

[Notebook](../../notebooks/04_recommendations.ipynb) · [Engine](../../gigroute/recommendation.py) · [Coverage](coverage.csv) · [Tests](../../tests/test_recommendation.py)

## 6.1 Design

Content-based matching compares a profile with listing attributes. Collaborative
filtering would need interaction histories from similar users. No trustworthy
application or acceptance labels exist here. This hybrid combines a fitted
earnings estimator and explicit preferences, so a new partner can receive
results immediately after completing a profile. No third predictive model
was trained. The workforce forecast stays on the company side.

## 6.2–6.4 Candidates, money and travel

The demo snapshot starts at midnight Pune time on 28 December 2026. Rebuild
catalog(offers, warehouses, companies, as_of=...) when time or listing state
changes. The snapshot includes all future Published, Upcoming listings with
vacancies, matching warehouse ownership and area, and Approved companies.
The final package extends to 10 January. The original seven-day OPEN_END
does not truncate it. Start times in the source are timezone-naive Pune times.
Availability controls this personalized list. It does not certify future
attendance, contractual eligibility or permission to work.

Use a manually chosen area center if supplied. Otherwise use valid coordinates
only with explicit Boolean consent. Fall back to the home area center. Geopy
computes geodesic distance once per site. Include sites at or inside the limit
before rounding. No partner coordinates are returned. An approximate center
can change rankings near the limit. Road routes and browser GPS are Day 10 work.

Use the Day 4 pipeline on reachable rows with the partner's INR/km rate.
The comparison amount is predicted net plus fixed pay once, excluding commute.
The model already takes offered incentives as input. Never add the bonus again.
Its test MAE was INR 112.91 and it missed 40 of 42 negative pre-fixed-pay
outcomes. All estimates and listings are simulated.

## 6.5–6.7 Normalization and ranking

| Component | Points before weighting | Weight |
|---|---|---:|
| E | Clip 80 × estimated take-home / positive target to 0–100 | 40% |
| L | 70 × (1 − distance / positive limit) plus 30 for a preferred area | 25% |
| T | 100 for a matching shift, otherwise 0 | 20% |
| I | Clip 100 × advertised bonus / INR 400 to 0–100 | 15% |

The four weights come from the project specification. The normalization
parameters are design choices. Meeting the target yields 80 earnings points
and exceeding it by 25% reaches 100. A shorter trip earns more points, with
a separate area preference. INR 400 is the current maximum advertised bonus.
These fixed scales keep unrelated new listings from changing existing scores.
Conditional incentives have deliberate extra influence, even when some
thresholds are difficult to reach. The explanation states the order threshold.

Sort the weighted sum (four decimal places) descending, then take-home descending,
distance ascending and listing ID ascending. Scores do not represent
probabilities. Preferences are soft. To require a minimum use the
meets_minimum column as shown in the notebook.

## 6.8–6.9 Verification

The audit checked all 500 profiles. The 286 unavailable profiles had no
results. All 214 available profiles had eligible listings (median 64) and
at least one estimate meeting their target. The top result met the target
for 208 and matched shift for 212. Across all top-five lists 119 of 160
listings appeared. These are coverage and rule checks, not acceptance accuracy.
The measured 82.29 ms median and 93.07 ms 95th percentile for available
profiles exclude loading the model and catalog. Timing varies by machine.

For P0001, O01826 earned 40 earnings points, about 14.42 location points,
20 shift points and 15 incentive points. The total was 89.42 despite the
area mismatch. Changing only the preferred shift to Evening selected O01810.

From the project root run these commands in PowerShell to refresh coverage
and run the tests. The notebook's editable cell changes an in-memory profile.
The later dashboard should refresh the catalog and reuse the trusted model.

~~~powershell
.\.venv\Scripts\python.exe -m gigroute.evaluate_recommendations
.\.venv\Scripts\python.exe -m unittest discover -s tests
~~~
