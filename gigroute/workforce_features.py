"""Day 3.2: one-day-ahead inputs for each home area and shift."""
import pandas as pd

from .config import AREA_CENTERS, HISTORY_START, HISTORY_END, SHIFT_HOURS
from .earnings_features import DATA

KEY = ["date", "area", "shift"]
TARGET = "available_partner_count"
FEATURES = ["area", "shift", "day_of_week", "month", "is_weekend",
            "registered_partner_count", "prior_count_7d", "prior_rate_7d"]


def build(history):
    df = history.copy()
    df["date"] = pd.to_datetime(df.date)
    grid = pd.MultiIndex.from_product(
        [pd.date_range(HISTORY_START, HISTORY_END), AREA_CENTERS.keys(), SHIFT_HOURS.keys()],
        names=KEY)
    if not df.set_index(KEY).index.sort_values().equals(grid.sort_values()):
        raise ValueError("Expected exactly one row per date, area and shift")
    registered = df.registered_partner_count
    if not (registered.gt(0) & df[TARGET].between(0, registered) & df.is_simulated.eq(True)).all():
        raise ValueError("Invalid workforce snapshot")
    df = df.sort_values(KEY).reset_index(drop=True)
    df["day_of_week"] = df.date.dt.day_of_week
    df["month"] = df.date.dt.month
    df["is_weekend"] = df.day_of_week >= 5
    df["rate"] = df[TARGET] / df.registered_partner_count
    # The complete grid makes seven observations exactly seven consecutive days.
    groups = df.groupby(["area", "shift"])
    for source, output in [(TARGET, "prior_count_7d"), ("rate", "prior_rate_7d")]:
        df[output] = groups[source].transform(lambda s: s.shift(1).rolling(7).mean())
    return (df.dropna(subset=["prior_count_7d", "prior_rate_7d"])
            [["date", "is_simulated", *FEATURES, TARGET]].reset_index(drop=True))


def export():
    df = build(pd.read_csv(DATA / "workforce_history.csv"))
    path = DATA / "features/workforce.csv"
    path.parent.mkdir(exist_ok=True)
    df.to_csv(path, index=False)
    print(len(df), "eligible rows from", df.date.min().date(), "to", df.date.max().date())
    print(df.head(1).to_string(index=False))


if __name__ == "__main__":
    export()
