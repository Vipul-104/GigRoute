"""Shared pre-shift transforms and historical error bands for the dashboards."""
import numpy as np
from scipy.special import ndtr

from .earnings_features import DATA

MODELS = DATA.parents[1] / "models"
PAY = MODELS / "shift_pay.joblib"
SUPPLY = MODELS / "area_supply.joblib"


def pay_features(x):
    # No completed-order counts, realized costs or bonus outcomes.
    orders = x.shift_hours * x.estimated_orders_per_hour
    margin = x.payment_per_delivery - x.average_delivery_distance_km * x.fuel_cost_per_km
    distance_to_bonus = orders - x.incentive_threshold_orders + .5
    return x.assign(expected_orders=orders, margin_per_order=margin,
                    expected_margin=margin * orders,
                    bonus_signal=x.incentive_amount * ndtr(distance_to_bonus / 3),
                    orders_above_threshold=distance_to_bonus)


def supply_features(x):
    return x.assign(area_shift=x.area + "/" + x["shift"],
                    weekday_shift=x.day_of_week.astype(str) + "/" + x["shift"])


def point(bundle, x):
    if bundle["task"] == "pay":
        return bundle["model"].predict(pay_features(x))
    pred = bundle["model"].predict(supply_features(x))
    return np.clip(pred, 0, x.registered_partner_count.to_numpy())


def bands(bundle, predictions, offset=0):
    """Central 80% empirical error range and fraction below zero after fixed pay."""
    residuals = bundle["errors"]
    center = np.asarray(predictions) + np.asarray(offset)
    lo, hi = np.quantile(residuals, [.1, .9])
    risk = np.searchsorted(residuals, -center, side="left") / len(residuals)
    return center + lo, center + hi, risk

