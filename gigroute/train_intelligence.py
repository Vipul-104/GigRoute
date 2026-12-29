"""Select on past windows. Compare against the frozen Day 4/5 models."""
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from . import train_earnings as pay, train_workforce as supply
from . import intelligence as ai
from .prepare import TEST_START, encoder
from .workforce_prediction import inputs

REPORT = pay.ROOT / "docs" / "intelligence"


def fit(task, frame, name):
    if task == "pay":
        x = ai.pay_features(frame[pay.FEATURES + ["incentive_threshold_orders"]])
        categories = ["area", "company_id", "day_of_week"]
        target = pay.TARGET
        baseline = pay.pipeline("forest") if name == "forest" else None
    else:
        x = ai.supply_features(frame[supply.FEATURES])
        categories = ["area", "shift", "day_of_week", "area_shift", "weekday_shift"]
        target = supply.TARGET
        if name == "forest":
            return dict(task=task, name=name, model=supply.fit(frame))
        # Month is an ordinal extrapolation across the year boundary.
        x = x.drop(columns="month")
        baseline = None
    model = baseline if baseline is not None else make_pipeline(
        encoder(list(x), categories), StandardScaler(), Ridge(alpha=30))
    model.fit(x, frame[target])
    return dict(task=task, name=name, model=model)


def validation_sets(task, training, history):
    if task == "pay":
        for early, later in pay.windows(training):
            yield early, later[pay.FEATURES + ["incentive_threshold_orders"]], later[pay.TARGET].to_numpy()
    else:
        for days in (42, 28, 14):
            start = TEST_START - pd.Timedelta(days=days)
            x = inputs(history, start, 14)
            observed = x[supply.KEY].merge(training, on=supply.KEY, validate="one_to_one")
            if len(observed) != len(x):
                raise ValueError("Incomplete supply window")
            yield training[training.date < start], x[supply.FEATURES], observed[supply.TARGET].to_numpy()


def select(task, training, history, results):
    errors = {"forest": [], "ridge": []}
    for fold, (early, x, y) in enumerate(validation_sets(task, training, history), 1):
        for name, residuals in errors.items():
            pred = ai.point(fit(task, early, name), x)
            residuals.extend(y - pred)
            results.append(dict(task=task, fold=fold, model=name, rows=len(y),
                                MAE=mean_absolute_error(y, pred)))
    winner = min(errors, key=lambda name: np.mean(np.abs(errors[name])))
    bundle = fit(task, training, winner)
    bundle["errors"] = np.sort(errors[winner])
    if task == "pay":
        bundle["known_companies"] = sorted(training.company_id.unique())
        fields = [f for f in pay.FEATURES if f not in ("area", "company_id", "day_of_week")]
        fields.append("incentive_threshold_orders")
        bundle["bounds"] = {f: (float(training[f].min()), float(training[f].max())) for f in fields}
    return bundle, np.sort(errors["forest"])


def evaluate(bundle, x, y, baseline, fixed=0):
    pred = ai.point(bundle, x)
    lower, upper, risk = ai.bands(bundle, pred, fixed)
    actual = y + fixed
    if bundle["task"] == "supply":
        lower = np.maximum(0, np.floor(lower))
        upper = np.minimum(x.registered_partner_count.to_numpy(), np.ceil(upper))
    rows = []
    for name, values in [("original", baseline), ("selected", pred)]:
        entry = dict(task=bundle["task"], version=name, rows=len(y),
                     MAE=mean_absolute_error(y, values), RMSE=root_mean_squared_error(y, values))
        if name == "selected":
            entry["coverage"] = np.mean((actual >= lower) & (actual <= upper))
            entry["mean_width"] = np.mean(upper - lower)
        if bundle["task"] == "pay":
            losses = y < 0
            flagged = (values + fixed < 0) if name == "original" else (risk >= .1)
            entry.update(net_losses=losses.sum(), negative_predictions_on_losses=((values < 0) & losses).sum(),
                         loss_MAE=mean_absolute_error(y[losses], values[losses]),
                         final_losses=(actual < 0).sum(), final_loss_alerts=flagged.sum(),
                         final_losses_flagged=(flagged & (actual < 0)).sum())
        rows.append(entry)
    return rows


def run():
    earnings = pay.dataset()
    terms = pd.read_csv(pay.DATA / "opportunities.csv",
                        usecols=["opportunity_id","incentive_threshold_orders","shift_payment"])
    training = earnings["train"].merge(terms, on="opportunity_id", how="left", validate="many_to_one")
    history, workforce = supply.dataset()
    folds = []
    pay_model, _ = select("pay", training, None, folds)
    supply_model, forest_errors = select("supply", workforce["train"], history, folds)
    REPORT.mkdir(exist_ok=True)
    validation = pd.DataFrame(folds)
    validation.to_csv(REPORT / "validation.csv", index=False)
    print(validation.groupby(["task", "model"]).MAE.mean(), flush=True)
    test = earnings["test"].merge(terms, on="opportunity_id", how="left", validate="many_to_one")
    base = joblib.load(pay.MODEL).predict(test[pay.FEATURES])
    scores = evaluate(pay_model, test[pay.FEATURES + ["incentive_threshold_orders"]],
                      test[pay.TARGET].to_numpy(), base, test.shift_payment.to_numpy())
    # Stress-test company cold starts. Refit without any records for the evaluated company.
    unseen = []
    for cid, group in test.groupby("company_id"):
        cold = fit("pay", training[training.company_id != cid], pay_model["name"])
        pred = ai.point(cold, group[pay.FEATURES + ["incentive_threshold_orders"]])
        unseen.append(dict(company_id=cid, rows=len(group), MAE=mean_absolute_error(group[pay.TARGET], pred)))
    pd.DataFrame(unseen).to_csv(REPORT / "unseen_companies.csv", index=False)
    future = inputs(history, TEST_START, 14)
    actual = future[supply.KEY].merge(workforce["test"], on=supply.KEY, validate="one_to_one")
    base = joblib.load(supply.MODEL).predict(future[supply.FEATURES])
    scores += evaluate(supply_model, future[supply.FEATURES], actual[supply.TARGET].to_numpy(), base)
    # Retain the shipped supply forest. The challenger failed to improve 14-day MAE.
    retained = dict(task="supply", name="forest", model=joblib.load(supply.MODEL), errors=forest_errors)
    current = evaluate(retained, future[supply.FEATURES], actual[supply.TARGET].to_numpy(), base)[1]
    current["version"] = "deployed"
    scores.append(current)
    metrics = pd.DataFrame(scores)
    metrics.to_csv(REPORT / "evaluation.csv", index=False)
    print(metrics.round(3).to_string(index=False))
    for bundle, path in [(pay_model, ai.PAY), (retained, ai.SUPPLY)]:
        joblib.dump(bundle, path, compress=3)


if __name__ == "__main__":
    run()
