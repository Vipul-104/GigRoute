"""Seven-day forecasts of recorded simulated deliveries, not order requests."""
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge

from .config import AREA_CENTERS, DEMO_DATE, HISTORY_START, SHIFT_HOURS
from .intelligence import MODELS
from .workforce_features import DATA, KEY

MODEL = MODELS / "delivery_volume.joblib"
GROUP = ["area", "shift"]


def prepare(logs):
    dates = pd.to_datetime(logs.earning_date)
    if (logs.earning_record_id.duplicated().any() or logs.empty
            or not (logs.is_simulated.eq(True) & logs.completed_deliveries.ge(0)
                    & logs.area.isin(AREA_CENTERS) & logs["shift"].isin(SHIFT_HOURS)
                    & dates.ge(pd.Timestamp(HISTORY_START)) & dates.lt(pd.Timestamp(DEMO_DATE))).all()):
        raise ValueError("Invalid simulated delivery history")
    counts = logs.assign(date=dates.dt.normalize()).groupby(KEY).agg(
        deliveries=("completed_deliveries", "sum"), reports=("earning_record_id", "size"))
    grid = pd.MultiIndex.from_product([pd.date_range(HISTORY_START, DEMO_DATE, inclusive="left"),
                                      AREA_CENTERS, SHIFT_HOURS], names=KEY)
    return counts.reindex(grid, fill_value=0).reset_index()


def features(history):
    future = pd.MultiIndex.from_product([pd.date_range(DEMO_DATE, periods=7),
                                         AREA_CENTERS, SHIFT_HOURS], names=KEY)
    df = pd.concat([history, future.to_frame(index=False)], ignore_index=True).sort_values(KEY)
    # Even the last forecast day can only see records before the seven-day horizon.
    groups = df.groupby(GROUP)
    df["last_week"] = groups.deliveries.shift(7)
    df["volume_28d"] = groups.deliveries.transform(lambda x: x.shift(7).rolling(28).mean())
    df["active_days"] = groups.reports.transform(lambda x: x.gt(0).shift(7).rolling(28).sum())
    df["weekday"] = df.date.dt.day_of_week
    return df.dropna(subset=["volume_28d"]).reset_index(drop=True)


def train():
    logs = pd.read_csv(DATA / "historical_earnings.csv")
    history = prepare(logs)
    history.to_csv(DATA / "features/demand.csv", index=False)
    df = features(history)
    x = pd.get_dummies(df[GROUP + ["weekday", "last_week", "volume_28d", "active_days"]],
                       columns=GROUP + ["weekday"], dtype=float)
    origin = pd.Timestamp(DEMO_DATE)
    week = pd.Timedelta(days=7)
    candidates = {"28-day mean": None, "Ridge": Ridge(alpha=20),
                  "Random forest": RandomForestRegressor(n_estimators=100, min_samples_leaf=15,
                                                         random_state=42)}

    def predict(name, cutoff):
        past = df.date < cutoff
        batch = df.date.between(cutoff, cutoff+week, inclusive="left")
        model = candidates[name]
        if model is None:
            return df.loc[batch, "volume_28d"].to_numpy()
        model.fit(x[past], df.loc[past, "deliveries"])
        return model.predict(x[batch]).clip(min=0)

    def error(name, cutoff):
        actual = df.loc[df.date.between(cutoff, cutoff+week, inclusive="left"), "deliveries"]
        return float(np.abs(actual.to_numpy()-predict(name, cutoff)).mean())

    scores = {name: error(name, origin-2*week) for name in candidates}
    winner = min(scores, key=scores.get)
    test = error(winner, origin-week)
    forecast = df.loc[df.date >= origin, KEY + ["active_days"]].copy()
    forecast["volume"] = predict(winner, origin)
    capacity = float(logs.completed_deliveries.median())
    if capacity <= 0:
        raise ValueError("Expected positive median deliveries per report")
    bundle = dict(winner=winner, validation=scores, test_mae=test, capacity=capacity,
                  model=candidates[winner], columns=list(x), forecast=forecast)
    joblib.dump(bundle, MODEL)
    print(scores, winner, test, capacity, len(forecast), history.deliveries.sum())


def staffing(forecast, supply, capacity):
    if not np.isfinite(capacity) or capacity <= 0:
        raise ValueError("Capacity must be positive")
    plan = forecast.merge(supply[KEY + ["predicted_available"]], on=KEY, how="left", validate="one_to_one")
    if plan.predicted_available.isna().any():
        raise ValueError("Missing supply forecast")
    plan["partners"] = np.ceil(plan.volume/capacity).astype(int)
    plan["gap"] = (plan.partners-plan.predicted_available).clip(lower=0)
    return plan


if __name__ == "__main__":
    train()

