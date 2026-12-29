"""Day 6. Rank simulated upcoming listings using pre-shift information only."""
import numpy as np
import pandas as pd
from geopy.distance import geodesic

from .config import AREA_CENTERS, DEMO_DATE, SHIFT_HOURS, within_demo_bounds
from .earnings_prediction import DATA, estimate

WEIGHTS = {"earnings_score": .40, "location_score": .25,
           "time_score": .20, "incentive_score": .15}
BONUS_REFERENCE = 400.0


def load_data():
    """Keep file access separate so dashboard code can supply database rows later."""
    partners = pd.read_csv(DATA / "delivery_partners.csv").set_index("partner_id")
    listings = catalog(*(pd.read_csv(DATA / f"{name}.csv") for name in
                         ("opportunities", "warehouses", "companies")))
    return partners, listings


def catalog(offers, warehouses, companies, as_of=DEMO_DATE):
    """Compare local Pune timestamps. Each listing must match its owner and area."""
    now = pd.Timestamp(as_of)
    if now.tzinfo is not None:
        now = now.tz_convert("Asia/Kolkata").tz_localize(None)
    sites = warehouses[["warehouse_id", "area", "company_id", "warehouse_name",
                        "latitude", "longitude"]]
    approved = companies.loc[companies.registration_status.eq("Approved"),
                             ["company_id", "company_name"]]
    starts = pd.to_datetime(offers.start_datetime)
    eligible = (offers.status.eq("Published") & offers.opportunity_period.eq("Upcoming")
                & offers.available_vacancies.gt(0) & starts.gt(now))
    rows = offers.loc[eligible].merge(sites, on=["warehouse_id", "company_id", "area"],
                                     validate="many_to_one")
    rows = rows.merge(approved, on="company_id", validate="many_to_one")
    if rows.opportunity_id.duplicated().any():
        raise ValueError("Duplicate listing IDs")
    return rows.reset_index(drop=True)


def granted(flag):
    # A nonempty string such as "False" must never grant permission.
    return isinstance(flag, (bool, np.bool_)) and bool(flag)


def origin(profile, manual_area=None):
    if manual_area is None and granted(profile["location_consent"]):
        point = profile["latitude"], profile["longitude"]
        if all(pd.notna(v) for v in point) and within_demo_bounds(*point):
            return point, "Shared location"
    area = manual_area if manual_area is not None else profile["home_area"]
    if area not in AREA_CENTERS:
        raise ValueError("Select a supported Pune area")
    return AREA_CENTERS[area], f"Area center ({area})"


def nearby(profile, listings, manual_area=None):
    limit = float(profile["maximum_travel_distance_km"])
    if not np.isfinite(limit) or limit <= 0:
        raise ValueError("Travel limit must be positive")
    start, source = origin(profile, manual_area)
    distances = {}
    if granted(profile["available_now"]):
        for site in listings.drop_duplicates("warehouse_id").itertuples():
            point = site.latitude, site.longitude
            if within_demo_bounds(*point):
                distances[site.warehouse_id] = geodesic(start, point).km
    km = listings.warehouse_id.map(distances).astype(float)
    return (listings.assign(distance_km=km, distance_source=source)
            .loc[km <= limit].drop(columns=["latitude", "longitude"]).copy())


def with_earnings(profile, candidates, model=None):
    if candidates.empty:
        return candidates.assign(predicted_net=np.nan, estimated_take_home=np.nan)
    amounts = estimate(candidates, float(profile["fuel_cost_per_km"]), model)
    return candidates.assign(**{key: amounts[key] for key in amounts
                                if key not in ("opportunity_id", "shift_payment", "is_simulated")})


def score(profile, candidates):
    """Use fixed scales so unrelated listings cannot change an offer's score."""
    minimum = float(profile["minimum_expected_earnings"])
    limit = float(profile["maximum_travel_distance_km"])
    if not np.isfinite([minimum, limit]).all() or minimum <= 0 or limit <= 0:
        raise ValueError("Minimum earnings and travel limit must be positive")
    if profile["preferred_shift"] not in SHIFT_HOURS or profile["preferred_working_area"] not in AREA_CENTERS:
        raise ValueError("Unknown preferred area or shift")
    rows = candidates.copy()
    values = rows[["estimated_take_home", "distance_km", "incentive_amount"]]
    if not np.isfinite(values.to_numpy(dtype=float)).all() or (rows.incentive_amount < 0).any():
        raise ValueError("Missing or invalid score inputs")
    rows["meets_minimum"] = rows.estimated_take_home.ge(minimum)
    rows["area_match"] = rows.area.eq(profile["preferred_working_area"])
    rows["shift_match"] = rows["shift"].eq(profile["preferred_shift"])
    rows["earnings_score"] = (80 * rows.estimated_take_home / minimum).clip(0, 100)
    rows["location_score"] = 70 * (1 - rows.distance_km / limit).clip(0, 1) + 30 * rows.area_match
    rows["time_score"] = 100 * rows.shift_match
    rows["incentive_score"] = (100 * rows.incentive_amount / BONUS_REFERENCE).clip(0, 100)
    rows["score"] = sum(rows[key] * weight for key, weight in WEIGHTS.items()).round(4)
    return rows


def explanation(row):
    pay = "Meets target" if row.meets_minimum else "Below target"
    shift = "Preferred shift" if row.shift_match else "Other shift"
    area = "preferred area" if row.area_match else "other area"
    bonus = (f"INR {row.incentive_amount:g} offered at {row.incentive_threshold_orders} orders"
             if row.incentive_amount else "No bonus offered")
    return (f"{pay} (estimated INR {row.estimated_take_home:.2f}). {shift}, {area}. "
            f"{row.distance_km:.2f} km straight-line. {bonus}.")


def recommend(profile, listings, *, model=None, manual_area=None):
    """Rank the output of catalog(). Rebuild the catalog when time or listing state changes."""
    candidates = nearby(profile, listings, manual_area)
    ranked = score(profile, with_earnings(profile, candidates, model))
    ranked = ranked.sort_values(["score", "estimated_take_home", "distance_km", "opportunity_id"],
                                ascending=[False, False, True, True], ignore_index=True)
    ranked.insert(0, "rank", np.arange(1, len(ranked)+1))
    ranked["explanation"] = [explanation(row) for row in ranked.itertuples()]
    return ranked
