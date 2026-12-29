"""Day 3.1. Run python -m gigroute.earnings_features from the project root."""
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path

import pandas as pd

from .config import DEMO_DATE

DATA = Path(__file__).resolve().parents[1] / "data" / "processed"
TERMS = [
    "company_id", "area", "shift_hours", "payment_per_delivery",
    "estimated_orders_per_hour", "incentive_amount", "average_delivery_distance_km",
]
FEATURES = [*TERMS, "fuel_cost_per_km", "day_of_week"]
TARGET = "net_earnings"


def prediction_inputs(offers, fuel_cost_per_km):
    """Use the same pre-shift fields for training and future listing comparisons."""
    x = offers[TERMS].copy()
    x["fuel_cost_per_km"] = fuel_cost_per_km
    x["day_of_week"] = pd.to_datetime(offers.start_datetime).dt.day_of_week.astype("int64")
    if x.isna().any().any():
        raise ValueError("Missing pre-shift inputs")
    return x


def checked_target(row):
    """Calculate labels separately so realized values cannot enter prediction_inputs."""
    gross = D(str(row.payment_per_delivery)) * int(row.completed_deliveries) + D(str(row.incentive_earned))
    fuel = (D(str(row.total_distance_km)) * D(str(row.fuel_cost_per_km))).quantize(
        D("0.01"), rounding=ROUND_HALF_UP)
    net = gross - fuel - D(str(row.other_expenses))
    recorded = tuple(D(str(v)) for v in (
        row.gross_earnings, row.fuel_expense, row.net_earnings, row.total_net_earnings))
    if recorded != (gross, fuel, net, net + D(str(row.shift_payment))):
        raise ValueError(f"Payment mismatch for {row.earning_record_id}")
    return float(net)


def build(earnings, offers, partners):
    """Return aligned features, labels and separate audit keys, sorted by shift."""
    e = earnings.sort_values(["earning_date", "earning_record_id"]).reset_index(drop=True)
    if e.earning_record_id.isna().any() or not e.earning_record_id.is_unique:
        raise ValueError("Invalid earning identifiers")
    listings = offers.set_index("opportunity_id")
    rates = partners.set_index("partner_id").fuel_cost_per_km
    if not listings.index.is_unique or not rates.index.is_unique:
        raise ValueError("Duplicate opportunity or partner identifier")
    matched = listings.loc[e.opportunity_id].reset_index(drop=True)
    dates = pd.to_datetime(matched.start_datetime).dt.normalize()
    if not (matched.opportunity_period.eq("Historical") &
            dates.lt(pd.Timestamp(DEMO_DATE)) & dates.eq(pd.to_datetime(e.earning_date))).all():
        raise ValueError("Expected historical shifts with matching dates")
    x = prediction_inputs(matched, e.partner_id.map(rates))
    if not x.eq(e[FEATURES]).all().all() or not matched.shift_payment.eq(e.shift_payment).all():
        raise ValueError("Listing terms or partner rate disagree with earnings")
    y = pd.Series([checked_target(r) for r in e.itertuples(index=False)], name=TARGET)
    audit = e[["earning_record_id", "opportunity_id", "earning_date", "is_simulated"]].copy()
    return x, y, audit


def export():
    x, y, audit = build(*(pd.read_csv(DATA / f"{name}.csv") for name in
                          ["historical_earnings", "opportunities", "delivery_partners"]))
    dest = DATA / "features"
    dest.mkdir(exist_ok=True)
    # One file keeps row alignment. Select FEATURES explicitly when fitting.
    frame = pd.concat([audit, x, y], axis=1)
    path = dest / "earnings.csv"
    frame.to_csv(path, index=False)
    pd.testing.assert_frame_equal(frame, pd.read_csv(path))
    print(f"{len(frame)} rows, {len(FEATURES)} predictors, {(y < 0).sum()} negative labels")


if __name__ == "__main__":
    export()
