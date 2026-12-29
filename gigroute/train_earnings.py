"""Day 4: expanding-window model selection, followed by one final evaluation."""
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from .config import RANDOM_SEED
from .earnings_features import FEATURES, TARGET, DATA
from .earnings_prediction import MODEL, estimate
from .prepare import FOLDER, TEST_START, TASKS, encoder, split

ROOT = DATA.parents[1]
REPORT = ROOT / "docs/day4"


def dataset():
    frame = pd.read_csv(FOLDER / "earnings.csv", parse_dates=["earning_date"])
    parts = split(frame, "earning_date")
    for key, rows in parts.items():
        ids = pd.read_csv(FOLDER / "earnings" / f"audit_{key}.csv")
        if rows.earning_record_id.tolist() != ids.earning_record_id.tolist():
            raise ValueError("Day 3 split mismatch")
    return parts


def windows(training):
    # Three successive ten-day validation windows, always using earlier days.
    for offset in (30, 20, 10):
        start = TEST_START - pd.Timedelta(days=offset)
        stop = start + pd.Timedelta(days=10)
        dates = training.earning_date
        yield training[dates < start], training[(dates >= start) & (dates < stop)]


def pipeline(name):
    transform = encoder(FEATURES, TASKS["earnings"][2])
    if name == "linear":
        estimator = LinearRegression()
    elif name == "forest":
        estimator = RandomForestRegressor(n_estimators=80, max_depth=12,
                                          min_samples_leaf=6, random_state=RANDOM_SEED, n_jobs=1)
    else:
        raise ValueError(name)
    return Pipeline([("encode", transform), ("regression", estimator)])


def scores(actual, predicted):
    return {"MAE": mean_absolute_error(actual, predicted),
            "RMSE": root_mean_squared_error(actual, predicted),
            "R2": r2_score(actual, predicted)}


def validate(training, name):
    results = []
    for train, valid in windows(training):
        model = pipeline(name).fit(train[FEATURES], train[TARGET])
        for part, rows in [("fit", train), ("validation", valid)]:
            pred = model.predict(rows[FEATURES])
            results.append(dict(model=name, window=valid.earning_date.min().date(),
                                partition=part, rows=len(rows), **scores(rows[TARGET], pred)))
    return pd.DataFrame(results)


def select(training):
    REPORT.mkdir(parents=True, exist_ok=True)
    folds = pd.concat([validate(training, name) for name in ("linear", "forest")])
    folds.to_csv(REPORT / "validation.csv", index=False)
    summary = folds.groupby(["model", "partition"])[["MAE", "RMSE", "R2"]].mean()
    print(summary.round(4))
    winner = summary.xs("validation", level="partition").MAE.idxmin()
    # Interpret raw inputs on the last validation window, before opening the test set.
    train, valid = list(windows(training))[-1]
    model = pipeline(winner).fit(train[FEATURES], train[TARGET])
    result = permutation_importance(model, valid[FEATURES], valid[TARGET],
                                    scoring="neg_mean_absolute_error", n_repeats=5,
                                    random_state=RANDOM_SEED, n_jobs=1)
    importance = pd.DataFrame(dict(feature=FEATURES, increase_MAE=result.importances_mean,
                                   sd=result.importances_std)).sort_values("increase_MAE", ascending=False)
    importance.to_csv(REPORT / "importance.csv", index=False)
    print(importance.round(2))
    return winner


def evaluate(winner, train, test):
    model = pipeline(winner).fit(train[FEATURES], train[TARGET])
    pred = model.predict(test[FEATURES])
    metrics = pd.DataFrame([dict(model=winner, rows=len(test), **scores(test[TARGET], pred))])
    metrics.to_csv(REPORT / "test_metrics.csv", index=False)
    print(metrics.round(4))
    detail = test[["earning_record_id", "opportunity_id", "earning_date", "area",
                   "shift_hours", "company_id", TARGET, "is_simulated"]].copy()
    detail["prediction"] = pred
    detail["error"] = pred - detail[TARGET]
    detail["absolute_error"] = detail.error.abs()
    detail.to_csv(REPORT / "test_predictions.csv", index=False)
    groups = []
    for col in ("shift_hours", "area", "company_id"):
        group = detail.groupby(col).agg(rows=("error","size"), MAE=("absolute_error","mean"),
                                        bias=("error","mean"))
        groups.append(group.rename_axis("value").reset_index().assign(group=col))
    pd.concat(groups).to_csv(REPORT / "errors.csv", index=False)
    print("Bias, median and P90 absolute error", detail.error.mean(),
          detail.absolute_error.median(), detail.absolute_error.quantile(.9))
    print(groups[0].round(2))
    print("Negative actual, predicted, correctly flagged:", (test[TARGET]<0).sum(),
          (pred<0).sum(), ((pred<0)&(test[TARGET]<0)).sum())
    MODEL.parent.mkdir(exist_ok=True)
    joblib.dump(model, MODEL, compress=3)
    restored = joblib.load(MODEL)
    np.testing.assert_array_equal(pred, restored.predict(test[FEATURES]))
    offers = pd.read_csv(DATA / "opportunities.csv").query("opportunity_period == 'Upcoming'")
    sample = estimate(offers, 2.0, restored)
    if len(sample) != 200 or not np.isfinite(sample.estimated_take_home).all():
        raise ValueError("Unexpected inference results")
    print(MODEL.stat().st_size, "bytes. Example for INR 2/km:")
    print(sample.loc[offers.status.eq("Published")].head(1).to_string(index=False))


if __name__ == "__main__":
    parts = dataset()
    selected = select(parts["train"])
    evaluate(selected, parts["train"], parts["test"])
