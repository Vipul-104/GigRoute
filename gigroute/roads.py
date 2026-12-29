"""Directed road estimates for the demo's morning, afternoon and evening shifts."""
from dataclasses import dataclass
import math

import requests

from .config import within_demo_bounds


@dataclass(frozen=True)
class Leg:
    km: float
    minutes: int

    def cost(self, rate):
        return round(self.km * rate * 100)


def matrix(points):
    """Return only reachable pairs. Reject malformed responses as a whole."""
    if not all(within_demo_bounds(*p) for p in points):
        return None
    coords = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
    try:
        response = requests.get("https://router.project-osrm.org/table/v1/driving/" + coords,
                                params={"annotations": "distance,duration"},
                                headers={"User-Agent": "GigRoute-Pune-Demo/1.0"},
                                timeout=8, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        if data["code"] != "Ok":
            return None
        routes = {}
        for i, a in enumerate(points):
            for j, b in enumerate(points):
                metres, seconds = data["distances"][i][j], data["durations"][i][j]
                if metres is None or seconds is None:
                    continue
                if not all(math.isfinite(x) and x >= 0 for x in (metres, seconds)):
                    return None
                routes[a, b] = Leg(metres/1000, math.ceil(seconds/60))
        return routes
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, OverflowError):
        return None


def choose(fixed, offers, target, limit, earliest, latest, gap, routes, sites, origin, rate):
    """Search chronological itineraries, keeping accepted shifts compulsory."""
    slots = {}
    for s in offers:
        key = s.start, s.end, sites[s.oid]
        if key not in slots or s.pay > slots[key].pay:
            slots[key] = s
    shifts = sorted([*fixed, *slots.values()], key=lambda s: s.start)
    best = None

    def visit(index, plan, legs, location, worked, net):
        nonlocal best
        if all(s in plan for s in fixed):
            elapsed = plan[-1].end - plan[0].start + legs[0].minutes if plan else 0
            score = (0, elapsed, -net) if net >= target else (1, -net, elapsed)
            if best is None or score < best[0]:
                best = score, plan, legs
        for i in range(index, len(shifts)):
            s = shifts[i]
            dest = sites[s.oid]
            leg = routes.get((location, dest))
            if (leg is not None and earliest <= s.start and s.end <= latest
                    and worked + s.minutes <= limit
                    and (not plan or plan[-1].end + gap + leg.minutes <= s.start)):
                visit(i+1, plan+[s], legs+[leg], dest, worked+s.minutes,
                      net+s.pay-leg.cost(rate))
            if s in fixed:
                break

    visit(0, [], [], origin, 0, 0)
    if best is None:
        return sorted(fixed, key=lambda s: s.start), [], "Cannot route accepted work within your limits. Travel costs excluded."
    return best[1], best[2], None


def route(start, end):
    """Translate between Folium latitude-first pairs and OSRM longitude-first pairs."""
    points = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in (start, end))
    try:
        response = requests.get("https://router.project-osrm.org/route/v1/driving/" + points,
                                params={"overview": "full", "geometries": "geojson"},
                                headers={"User-Agent": "GigRoute-Pune-Demo/1.0"},
                                timeout=6, allow_redirects=False)
        response.raise_for_status()
        payload = response.json()
        if payload["code"] != "Ok":
            return None
        data = payload["routes"][0]
        km, minutes = data["distance"]/1000, data["duration"]/60
        path = [(lat, lon) for lon, lat in data["geometry"]["coordinates"]]
        if (all(math.isfinite(v) and v >= 0 for v in (km, minutes))
                and len(path) >= 2 and all(within_demo_bounds(*pt) for pt in path)):
            return km, minutes, path
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, OverflowError):
        return None
    return None
