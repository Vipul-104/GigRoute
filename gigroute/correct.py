"""Run python -m gigroute.correct PATH_TO_FINAL_DATA_DIRECTORY."""
import csv
import sys
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from geopy.distance import geodesic

from .config import AREA_CENTERS as centers, RANDOM_SEED

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed"
FILES = dict(companies=8, warehouses=20, delivery_partners=500,
             opportunities=2000, historical_earnings=10000, workforce_history=2700)


def read(folder):
    tables = {}
    for name, count in FILES.items():
        with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            tables[name] = list(csv.DictReader(f))
        if len(tables[name]) != count:
            raise ValueError(name)
    return tables


def coords(row):
    if row.get("location_consent") == "False":
        return centers[row["home_area"]]
    return float(row["latitude"]), float(row["longitude"])


def reachable(p, site):
    return geodesic(coords(p), coords(site)).km <= float(p["maximum_travel_distance_km"])


def profiles(rng, partners, sites):
    # Simulate local population differences within nearby pairs.
    areas = list(centers)
    pairs = [("Karve Nagar","Kothrud"), ("Deccan","Shivajinagar"),
             ("Baner","Wakad"), ("Wakad","Hinjewadi"),
             ("Kharadi","Viman Nagar"), ("Viman Nagar","Hadapsar")]
    hubs = defaultdict(list)
    for site in sites:
        hubs[site["area"]].append(site)
    moved = set()
    for origin, dest in pairs:
        for _ in range(rng.integers(4, 11)):
            candidates = [p for p in partners if p["home_area"] == origin and p["partner_id"] not in moved]
            rng.shuffle(candidates)
            for p in candidates:
                origin = p["home_area"]
                trial = dict(p, home_area=dest)
                if p["location_consent"] == "True":
                    point = geodesic(kilometers=rng.uniform(.05, 1.2)).destination(
                        centers[dest], rng.uniform(0, 360))
                    trial.update(latitude=f"{point.latitude:.6f}", longitude=f"{point.longitude:.6f}")
                if all(reachable(trial, site) for site in hubs[origin]):
                    p.update(trial, preferred_working_area=origin)
                    moved.add(p["partner_id"])
                    break
            else:
                raise ValueError(f"No feasible relocation to {dest}")
    for p in partners:
        if not any(reachable(p, s) for s in hubs[p["preferred_working_area"]]):
            feasible = [a for a in areas if a != p["home_area"]
                        and any(reachable(p, s) for s in hubs[a])]
            p["preferred_working_area"] = str(rng.choice(feasible)) if feasible else p["home_area"]


def money(value):
    return value.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def outcomes(rng, row, p):
    # Demand is stochastic. Fulfil only trips that fit in the shift.
    hours = int(row["shift_hours"])
    demand = rng.poisson(hours * float(row["estimated_orders_per_hour"]))
    speed = {"Motorcycle": 25, "Scooter": 23, "Electric scooter": 22,
             "Bicycle": 14}[p["vehicle_type"]]
    speed *= rng.uniform(.78, 1.12)
    handling = 6 - min(int(p["experience_months"]), 60)/60
    remaining, km, n = 60*hours, 0., 0
    for _ in range(demand):
        trip = float(row["average_delivery_distance_km"]) * rng.uniform(.65, 1.35)
        remaining -= 60*trip/speed + handling*rng.uniform(.6, 1.4)
        if remaining < 0:
            break
        km += trip
        n += 1
    distance = money(D(str(km)))
    bonus = D(row["incentive_amount"]) if n >= int(row["incentive_threshold_orders"]) else D(0)
    gross = n*D(row["payment_per_delivery"]) + bonus
    fuel = money(distance*D(p["fuel_cost_per_km"]))
    net = gross - fuel - D(row["other_expenses"])
    row.update(completed_deliveries=n, total_distance_km=distance, incentive_earned=bonus,
               gross_earnings=money(gross), fuel_expense=fuel, net_earnings=money(net),
               total_net_earnings=money(net + D(row["shift_payment"])))


def generate(source, dest):
    tables = read(source)
    rng = np.random.default_rng(RANDOM_SEED)
    partners = tables["delivery_partners"]
    profiles(rng, partners, tables["warehouses"])
    by_id = {p["partner_id"]: p for p in partners}
    residents, assigned = defaultdict(list), defaultdict(set)
    for p in partners:
        residents[p["home_area"]].append(p)
    for r in tables["historical_earnings"]:
        p = by_id[r["partner_id"]]
        outcomes(rng, r, p)
        assigned[r["earning_date"], p["home_area"], r["shift"]].add(p["partner_id"])
    for r in tables["workforce_history"]:
        shift, area = r["shift"], r["area"]
        available = assigned[r["date"], area, shift].copy()
        for p in residents[area]:
            prob = {"Morning": .40, "Afternoon": .43, "Evening": .49}[shift]
            prob += .18 * (shift == p["preferred_shift"])
            prob += .05 * (shift == "Evening" and r["is_weekend"] == "True")
            if rng.random() < prob:
                available.add(p["partner_id"])
        r.update(registered_partner_count=len(residents[area]), available_partner_count=len(available))
    for name, rows in tables.items():
        path = dest / (name + ".csv")
        if name in ("companies", "warehouses", "opportunities"):
            path.write_bytes((source / path.name).read_bytes())
        else:
            with path.open("w", encoding="utf8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)


if __name__ == "__main__":
    from .verify_corrections import verify
    source = Path(sys.argv[1]).resolve()
    if source == OUTPUT.resolve():
        raise ValueError("Supply the unmodified final dataset as input")
    OUTPUT.mkdir(exist_ok=True)
    with TemporaryDirectory() as first, TemporaryDirectory() as second:
        generate(source, Path(first))
        generate(source, Path(second))
        files = list(Path(first).glob("*.csv"))
        for path in files:
            if path.read_bytes() != (Path(second)/path.name).read_bytes():
                raise ValueError(path.name)
        verify(source, Path(first))
        for path in files:
            (OUTPUT/path.name).write_bytes(path.read_bytes())
