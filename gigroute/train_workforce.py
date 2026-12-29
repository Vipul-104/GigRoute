"""Day 5: validation, holdout evaluation and simulated forecasts."""
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.pipeline import Pipeline

from .config import DEMO_DATE, RANDOM_SEED
from .prepare import FOLDER, TASKS, TEST_START, encoder, split
from .workforce_features import DATA, FEATURES, KEY, TARGET, build
from .workforce_prediction import MODEL, forecast, shortages

REPORT = DATA.parents[1] / "docs/day5"


def fit(rows):
    model = Pipeline([
        ("encode", encoder(FEATURES, TASKS["workforce"][2])),
        ("forest", RandomForestRegressor(n_estimators=100, max_depth=10,
                                        min_samples_leaf=20, random_state=RANDOM_SEED, n_jobs=1))
    ])
    return model.fit(rows[FEATURES], rows[TARGET])


def score(actual, pred):
    return dict(MAE=mean_absolute_error(actual, pred), RMSE=root_mean_squared_error(actual, pred))


def validate(train):
    results = []
    for offset in [30, 20, 10]:
        start = TEST_START - pd.Timedelta(days=offset)
        early = train[train.date < start]
        later = train[(train.date >= start) & (train.date < start + pd.Timedelta(days=10))]
        model = fit(early)
        for name, pred in [("seven_day", later.prior_count_7d), ("forest", model.predict(later[FEATURES]))]:
            results.append(dict(start=start.date(), model=name, train_rows=len(early),
                                valid_rows=len(later), **score(later[TARGET], pred)))
    folds = pd.DataFrame(results)
    REPORT.mkdir(exist_ok=True, parents=True)
    folds.to_csv(REPORT / "validation.csv", index=False)
    print(folds.round(4).to_string(index=False))
    importance = permutation_importance(model, later[FEATURES], later[TARGET],
        scoring="neg_mean_absolute_error", n_repeats=5, random_state=RANDOM_SEED, n_jobs=1)
    ranking = pd.DataFrame(dict(feature=FEATURES, increase_MAE=importance.importances_mean,
                                sd=importance.importances_std)).sort_values("increase_MAE", ascending=False)
    ranking.to_csv(REPORT / "importance.csv", index=False)
    print(ranking.round(4))
    return folds


def dataset():
    history = pd.read_csv(DATA / "workforce_history.csv", parse_dates=["date"])
    frame = build(history)
    saved = pd.read_csv(FOLDER / "workforce.csv", parse_dates=["date"])
    pd.testing.assert_frame_equal(frame, saved, check_dtype=False)
    return history, split(frame, "date")


def evaluate(history, train, test):
    REPORT.mkdir(exist_ok=True, parents=True)
    model = fit(train)
    print("Fit", score(train[TARGET], model.predict(train[FEATURES])))
    daily = pd.concat([forecast(history, date, model=model) for date in sorted(test.date.unique())])
    check = test.merge(daily[KEY+["estimate","predicted_available"]], on=KEY, validate="one_to_one")
    if len(check) != len(test):
        raise ValueError("Missing test observations")
    np.testing.assert_allclose(check.estimate, model.predict(check[FEATURES]))
    frozen = forecast(history, TEST_START, days=14, model=model)
    frozen = test.merge(frozen[KEY+["estimate"]], on=KEY, validate="one_to_one")
    frozen["baseline"] = frozen.groupby(["area","shift"]).prior_count_7d.transform("first")
    results = []
    for mode, data, base in [("daily", check, "prior_count_7d"), ("fixed_14d", frozen, "baseline")]:
        for name, field in [("seven_day", base), ("forest","estimate")]:
            results.append(dict(mode=mode, model=name, rows=len(data), **score(data[TARGET], data[field])))
    metrics = pd.DataFrame(results)
    print(metrics.round(4))
    metrics.to_csv(REPORT / "metrics.csv", index=False)
    check["error"] = check.estimate - check[TARGET]
    check["absolute_error"] = check.error.abs()
    check.to_csv(REPORT / "daily.csv", index=False)
    frozen[KEY+[TARGET,"estimate","baseline","is_simulated"]].to_csv(REPORT / "fixed_14d.csv", index=False)
    print(check.groupby("shift").absolute_error.mean(), check.absolute_error.quantile(.9))
    offers = pd.read_csv(DATA / "opportunities.csv", parse_dates=["start_datetime"])
    historic = offers[(offers.start_datetime >= TEST_START) & (offers.opportunity_period == "Historical")]
    gaps = shortages(check[KEY+[TARGET,"predicted_available","is_simulated"]], historic)
    gaps["observed_gap"] = (gaps.demand - gaps[TARGET]).clip(lower=0)
    print(pd.crosstab(gaps.observed_gap.gt(0), gaps.shortage.gt(0)))
    gaps.to_csv(REPORT / "gap_check.csv", index=False)
    MODEL.parent.mkdir(exist_ok=True, parents=True)
    joblib.dump(model, MODEL, compress=3)
    np.testing.assert_array_equal(joblib.load(MODEL).predict(test[FEATURES]), model.predict(test[FEATURES]))
    future = forecast(history, DEMO_DATE, days=14, model=model)
    future.to_csv(REPORT / "forecast.csv", index=False)
    published = offers[(offers.status == "Published") & (offers.opportunity_period == "Upcoming")]
    planned = shortages(future, published)
    planned.to_csv(REPORT / "published_demand.csv", index=False)
    print(len(planned), "published slots;", planned.shortage.gt(0).sum(), "positive gaps")
    print(planned.nlargest(3,"shortage").to_string(index=False))
    print("bytes",MODEL.stat().st_size)


if __name__ == "__main__":
    history, parts = dataset()
    validate(parts["train"])
    evaluate(history, parts["train"], parts["test"])
