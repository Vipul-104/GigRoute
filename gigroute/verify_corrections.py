"""Verify exported CSVs against the original final package."""
import sys
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

from geopy.distance import geodesic
from .correct import OUTPUT, centers, coords, money, reachable, read


def verify(source, folder):
    if not __debug__:
        raise RuntimeError("Validation requires Python without -O")
    old, new = read(source), read(folder)
    changes = {
        "delivery_partners": "home_area preferred_working_area latitude longitude",
        "historical_earnings": "completed_deliveries total_distance_km incentive_earned gross_earnings fuel_expense net_earnings total_net_earnings",
        "workforce_history": "registered_partner_count available_partner_count"}
    for name, rows in new.items():
        allowed = set(changes.get(name, "").split())
        for before, after in zip(old[name], rows, strict=True):
            assert before.keys() == after.keys() and after["is_simulated"] == "True"
            assert all(before[k] == after[k] for k in before.keys()-allowed)
        if name not in changes:
            assert (folder/(name+".csv")).read_bytes() == (source/(name+".csv")).read_bytes()

    def index(name, key):
        result = {r[key]:r for r in new[name]}
        assert len(result) == len(new[name])
        return result

    p = index("delivery_partners","partner_id")
    w = index("warehouses","warehouse_id")
    o = index("opportunities","opportunity_id")
    index("historical_earnings","earning_record_id")
    companies = index("companies","company_id")
    for s in w.values():
        assert s["company_id"] in companies and geodesic(coords(s), centers[s["area"]]).km <= 2
    for a in o.values():
        site = w[a["warehouse_id"]]
        assert all(site[k]==a[k] for k in ("area","company_id"))
        v = int(a["available_vacancies"])
        assert 0 <= v <= int(a["required_partners"]) and (v>0)==(a["status"]=="Published")
    for b in p.values():
        if b["location_consent"] == "False":
            assert b["latitude"] == b["longitude"] == ""
        else:
            assert b["location_consent"] == "True" and geodesic(coords(b), centers[b["home_area"]]).km <= 3
        assert any(reachable(b,s) for s in w.values() if s["area"]==b["preferred_working_area"])
    counts = Counter(b["home_area"] for b in p.values())
    assert len(counts)==10 and 30 <= min(counts.values()) < max(counts.values()) <= 75
    seen, trips, grid = set(), set(), set()
    assigned, loads = Counter(), Counter()
    cross = cap = offers = bonuses = total = 0
    for r in new["historical_earnings"]:
        a, b = o[r["opportunity_id"]], p[r["partner_id"]]
        assert a["opportunity_period"] == "Historical" and a["start_datetime"][:10]==r["earning_date"]
        assert all(r[k]==a[k] for k in r.keys() & a.keys())
        assert r["fuel_cost_per_km"]==b["fuel_cost_per_km"]
        slot = (r["partner_id"],r["earning_date"],r["shift"])
        assert slot not in seen
        seen.add(slot)
        trips.add((r["partner_id"],r["warehouse_id"]))
        assigned[r["earning_date"],b["home_area"],r["shift"]] += 1
        loads[r["opportunity_id"]] += 1
        cross += b["home_area"] != r["area"]
        n = int(r["completed_deliveries"])
        cap += n==int(int(r["shift_hours"])*1.4)
        total += n
        offers += D(r["incentive_amount"])>0
        bonus = D(r["incentive_amount"]) if n>=int(r["incentive_threshold_orders"]) else D(0)
        bonuses += bonus>0
        gross = n*D(r["payment_per_delivery"])+bonus
        fuel = money(D(r["total_distance_km"])*D(r["fuel_cost_per_km"]))
        net = gross-fuel-D(r["other_expenses"])
        assert [D(r[k]) for k in ("incentive_earned","gross_earnings","fuel_expense","net_earnings","total_net_earnings")] == [bonus,gross,fuel,net,net+D(r["shift_payment"])]
    assert all(reachable(p[i],w[j]) for i,j in trips)
    assert cross and Counter(loads.values())=={5:800,6:1000}
    for r in new["workforce_history"]:
        key = (r["date"],r["area"],r["shift"])
        assert key not in grid
        grid.add(key)
        assert assigned[key] <= int(r["available_partner_count"]) <= int(r["registered_partner_count"]) == counts[r["area"]]
    assert assigned.keys() <= grid
    print(counts, "cross-area shifts",cross,"deliveries",total,"old cap matches",cap,"bonuses",bonuses,"of",offers)
    print("Different preferences",sum(b["home_area"]!=b["preferred_working_area"] for b in p.values()))
    print("Changed homes",sum(b["home_area"]!=p[b["partner_id"]]["home_area"] for b in old["delivery_partners"]))


if __name__ == "__main__":
    verify(Path(sys.argv[1]), OUTPUT)
