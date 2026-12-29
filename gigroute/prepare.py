"""Build feature tables, then split before fitting any data-dependent transform."""
from datetime import timedelta

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder

from . import earnings_features as earnings, workforce_features as workforce
from .config import HISTORY_END

FOLDER = earnings.DATA / "features"
TEST_START = pd.Timestamp(HISTORY_END - timedelta(days=17))
TASKS = {
    "earnings": (earnings, "earning_date", ["company_id", "area", "day_of_week"]),
    "workforce": (workforce, "date", ["area", "shift", "day_of_week"]),
}


def encoder(features, categories):
    """Explicitly select columns so IDs and realized outcomes cannot pass through."""
    numbers = [field for field in features if field not in categories]
    return ColumnTransformer([
        ("categories", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categories),
        ("numbers", "passthrough", numbers),
    ], verbose_feature_names_out=False).set_output(transform="pandas")


def split(frame, date_field):
    dates = pd.to_datetime(frame[date_field])
    if dates.isna().any() or dates.max() > pd.Timestamp(HISTORY_END):
        raise ValueError("Missing or future shift dates")
    return {"train": frame.loc[dates < TEST_START], "test": frame.loc[dates >= TEST_START]}


def prepare(name):
    task, date_field, categories = TASKS[name]
    frame = pd.read_csv(FOLDER / f"{name}.csv")
    if frame.isna().any().any() or not frame.is_simulated.eq(True).all():
        raise ValueError(f"Invalid feature rows for {name}")
    parts = split(frame, date_field)
    transform = encoder(task.FEATURES, categories)
    transform.fit(parts["train"][task.FEATURES])
    dest = FOLDER / name
    dest.mkdir(exist_ok=True)
    joblib.dump(transform, dest / "encoder.joblib")
    for label, rows in parts.items():
        x = transform.transform(rows[task.FEATURES]).astype("float64")
        y = rows[[task.TARGET]]
        if x.empty or not np.isfinite(x.to_numpy()).all() or not np.isfinite(y.to_numpy()).all():
            raise ValueError(f"Empty or nonfinite data in {name}/{label}")
        audit = rows[["earning_record_id", "opportunity_id", date_field, "is_simulated"]
                     if name == "earnings" else [*workforce.KEY, "is_simulated"]]
        for kind, table in [("X", x), ("y", y), ("audit", audit)]:
            table.to_csv(dest / f"{kind}_{label}.csv", index=False)
        print(name, label, x.shape, rows[date_field].min(), rows[date_field].max())


if __name__ == "__main__":
    earnings.export()
    workforce.export()
    for name in TASKS:
        prepare(name)
