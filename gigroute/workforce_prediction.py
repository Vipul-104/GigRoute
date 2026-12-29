"""Area-wide simulated forecasts. All dates are local Pune calendar dates."""
import joblib
import numpy as np
import pandas as pd

from .config import AREA_CENTERS, SHIFT_HOURS
from . import intelligence as ai
from .workforce_features import DATA, FEATURES, KEY, TARGET

MODEL = DATA.parents[1] / "models/workforce.joblib"
REGISTERED = "registered_partner_count"


def inputs(history, origin, days=1):
    """Forecast from the start of origin, freezing observations for all horizons."""
    start = pd.Timestamp(origin).normalize()
    if not 1 <= days <= 14:
        raise ValueError("Choose 1 to 14 days")
    dates = pd.to_datetime(history.date)
    past = history.loc[(dates >= start - pd.Timedelta(days=7)) & (dates < start)].copy()
    past["date"] = dates.loc[past.index]
    group = ["area", "shift"]
    grid = pd.MultiIndex.from_product([pd.date_range(end=start, periods=8)[:-1],
                                       AREA_CENTERS.keys(), SHIFT_HOURS.keys()], names=KEY)
    if not past.set_index(KEY).index.sort_values().equals(grid.sort_values()):
        raise ValueError("Need seven complete prior days per area and shift")
    if not (past[REGISTERED].gt(0) & past[TARGET].between(0, past[REGISTERED])).all():
        raise ValueError("Invalid historical supply")
    past["rate"] = past[TARGET] / past[REGISTERED]
    summary = past.sort_values("date").groupby(group).agg(
        registered_partner_count=(REGISTERED, "last"),
        prior_count_7d=(TARGET, "mean"), prior_rate_7d=("rate", "mean"))
    future = pd.MultiIndex.from_product([pd.date_range(start, periods=days),
                                         AREA_CENTERS.keys(), SHIFT_HOURS.keys()], names=KEY)
    x = future.to_frame(index=False).join(summary, on=group)
    x["day_of_week"] = x.date.dt.day_of_week
    x["month"] = x.date.dt.month
    x["is_weekend"] = x.day_of_week >= 5
    return x[["date", *FEATURES]]


def forecast(history, origin, days=1, model=None):
    bundle = joblib.load(ai.SUPPLY) if model is None else None
    if bundle is not None:
        model = bundle["model"]
    x = inputs(history, origin, days)
    out = x[KEY + [REGISTERED]].copy()
    out["estimate"] = np.clip(model.predict(x[FEATURES]), 0, x[REGISTERED].to_numpy())
    out["predicted_available"] = np.floor(out.estimate + .5).astype(int)
    if bundle is not None:
        low, high, _ = ai.bands(bundle, out.estimate)
        out["low_supply"] = np.clip(np.floor(low), 0, x[REGISTERED].to_numpy()).astype(int)
        out["high_supply"] = np.clip(np.ceil(high), 0, x[REGISTERED].to_numpy()).astype(int)
    out["is_simulated"] = True
    return out


def shortages(supply, offers, demand_field="required_partners"):
    """Aggregate concurrent demand once before comparing with local supply."""
    if demand_field not in ("required_partners", "available_vacancies"):
        raise ValueError("Unknown staffing measure")
    if offers.opportunity_id.duplicated().any() or not offers[demand_field].ge(0).all():
        raise ValueError("Invalid demand")
    dated = offers.assign(date=pd.to_datetime(offers.start_datetime).dt.normalize())
    demand = dated.groupby(KEY, as_index=False, dropna=False).agg(
        demand=(demand_field, "sum"), listings=("opportunity_id", "size"))
    result = demand.merge(supply, on=KEY, how="left", validate="one_to_one")
    if result.predicted_available.isna().any():
        raise ValueError("Demand outside forecast coverage")
    result["shortage"] = (result.demand - result.predicted_available).clip(lower=0)
    return result
