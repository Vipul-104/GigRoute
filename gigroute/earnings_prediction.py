"""Pre-shift estimates for simulated offers. Load only trusted local artifacts."""
import joblib
import numpy as np

from .earnings_features import DATA, prediction_inputs
from . import intelligence as ai

MODEL = DATA.parents[1] / "models/earnings.joblib"


def estimate(offers, fuel_cost_per_km, model=None):
    """One partner rate and a batch of listings. Return INR estimates indexed like offers."""
    if not np.isfinite(fuel_cost_per_km) or fuel_cost_per_km < 0:
        raise ValueError("Expected a nonnegative operating cost per km")
    if model is None:
        model = joblib.load(ai.PAY)
    inputs = prediction_inputs(offers, fuel_cost_per_km)
    if not np.isfinite(offers.shift_payment).all():
        raise ValueError("Missing shift pay")
    result = offers[["opportunity_id", "shift_payment"]].copy()
    if isinstance(model, dict):
        inputs["incentive_threshold_orders"] = offers.incentive_threshold_orders
        if not np.isfinite(inputs.incentive_threshold_orders).all():
            raise ValueError("Invalid bonus threshold")
        net = ai.point(model, inputs)
        low, high, risk = ai.bands(model, net, offers.shift_payment)
        result["pay_low"] = low.round(2)
        result["pay_high"] = high.round(2)
        result["downside"] = risk >= .10
        result["limited_history"] = ~inputs.company_id.isin(model["known_companies"])
        for field, (minimum, maximum) in model["bounds"].items():
            result["limited_history"] |= ~inputs[field].between(minimum, maximum)
    else:
        net = model.predict(inputs)
    result["predicted_net"] = net.round(2)
    result["estimated_take_home"] = (result.predicted_net + result.shift_payment).round(2)
    result["is_simulated"] = True
    return result
