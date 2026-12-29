"""Company operations. uid always comes from the authenticated session."""
import math
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta

from geopy.distance import geodesic

from .auth import TYPES, require_role
from . import demo_companies
from .config import AREA_CENTERS, DEMO_DATE, SHIFT_HOURS, within_demo_bounds


def owner(db, uid):
    if isinstance(uid, demo_companies.Workspace):
        return demo_companies.resolve(db, uid)
    return require_role(db, uid, "company")["company_id"]


@contextmanager
def writing(db, uid):
    # Serialize capacity checks and their updates, including competing sessions.
    with db:
        db.execute("BEGIN IMMEDIATE")
        yield owner(db, uid)


def profile(db, uid):
    return dict(db.execute("SELECT * FROM companies WHERE company_id=?", (owner(db, uid),)).fetchone())


def update_profile(db, uid, name, category):
    if not 1 <= len(name.strip()) <= 80 or category not in TYPES:
        raise ValueError("Enter a company name and supported category.")
    with writing(db, uid) as cid:
        db.execute("UPDATE companies SET company_name=?, company_type=? WHERE company_id=?",
                   (name.strip(), category, cid))


def sites(db, uid):
    return [dict(row) for row in db.execute(
        "SELECT * FROM warehouses WHERE company_id=? ORDER BY warehouse_name", (owner(db, uid),))]


def _site(db, cid, wid):
    row = db.execute("SELECT * FROM warehouses WHERE company_id=? AND warehouse_id=?", (cid, wid)).fetchone()
    if not row:
        raise PermissionError("Warehouse unavailable.")
    return row


def save_site(db, uid, name, area, latitude, longitude, radius, wid=None):
    if not 1 <= len(name.strip()) <= 80 or area not in AREA_CENTERS:
        raise ValueError("Enter a warehouse name and supported area.")
    if not within_demo_bounds(latitude, longitude) or not math.isfinite(radius) or radius <= 0:
        raise ValueError("Check the Pune coordinates and positive search radius.")
    with writing(db, uid) as cid:
        values = (name.strip(), area, latitude, longitude, radius)
        if wid is None:
            wid = "W" + secrets.token_hex(8)
            db.execute("""INSERT INTO warehouses(warehouse_name,area,latitude,longitude,
                       required_radius_km,company_id,warehouse_id) VALUES(?,?,?,?,?,?,?)""",
                       (*values, cid, wid))
        else:
            site = _site(db, cid, wid)
            if area != site["area"] and db.execute(
                    "SELECT 1 FROM opportunities WHERE warehouse_id=?", (wid,)).fetchone():
                raise ValueError("This area is linked to listings. Register a separate site for another area.")
            db.execute("""UPDATE warehouses SET warehouse_name=?,area=?,latitude=?,longitude=?,
                       required_radius_km=? WHERE company_id=? AND warehouse_id=?""", (*values, cid, wid))
    return wid


def nearby(db, uid, wid, radius, shift=None, preferred_only=False):
    """Only counts leave this function. Use each profile once, at its latest location."""
    site = _site(db, owner(db, uid), wid)
    if not math.isfinite(radius) or radius <= 0 or (shift and shift not in SHIFT_HOURS):
        raise ValueError("Check radius and shift.")
    totals = {s: 0 for s in SHIFT_HOURS}
    approximate = 0
    rows = db.execute("""SELECT p.preferred_shift,p.home_area,p.preferred_working_area,
        p.maximum_travel_distance_km,l.latitude,l.longitude
        FROM partners p JOIN partner_availability a USING(partner_id)
        LEFT JOIN users u ON u.user_id=p.user_id
        LEFT JOIN location_updates l ON p.location_consent=1 AND l.location_id=(
            SELECT MAX(location_id) FROM location_updates WHERE partner_id=p.partner_id)
        WHERE a.available_now=1 AND (p.user_id IS NULL OR u.active=1)""")
    for row in rows:
        if shift and row["preferred_shift"] != shift:
            continue
        if preferred_only and row["preferred_working_area"] != site["area"]:
            continue
        fallback = row["latitude"] is None
        start = AREA_CENTERS.get(row["home_area"]) if fallback else (row["latitude"], row["longitude"])
        if start and geodesic(start, (site["latitude"], site["longitude"])).km <= min(
                radius, row["maximum_travel_distance_km"]):
            totals[row["preferred_shift"]] += 1
            approximate += int(fallback)
    return {"total": sum(totals.values()), "by_shift": totals, "area_center": approximate}


def area_plan(db, uid, area, day, supply):
    """Compare only this company's concurrent published requirements with shared area supply."""
    from .workforce_prediction import shortages
    import pandas as pd
    cid = owner(db, uid)
    predicted = supply.loc[(supply.area == area) & (supply.date == pd.Timestamp(day))].copy()
    if len(predicted) != len(SHIFT_HOURS):
        raise ValueError("No forecast for this area and date.")
    offers = pd.read_sql_query("""SELECT opportunity_id,start_datetime,area,shift,required_partners
        FROM opportunities WHERE company_id=? AND area=? AND date(start_datetime)=?
        AND status='Published' AND opportunity_period='Upcoming'""", db, params=(cid,area,day.isoformat()))
    demand = {} if offers.empty else shortages(predicted, offers).set_index("shift").demand.to_dict()
    columns = [k for k in ("predicted_available", "low_supply", "high_supply") if k in predicted]
    plan = predicted.set_index("shift").loc[list(SHIFT_HOURS), columns]
    plan["required"] = [demand.get(s, 0) for s in plan.index]
    plan["gap"] = (plan.required - plan.predicted_available).clip(lower=0)
    return plan


def listings(db, uid):
    return [dict(r) for r in db.execute("""SELECT o.*,w.warehouse_name,
        (SELECT count(*) FROM applications a WHERE a.opportunity_id=o.opportunity_id) AS applications
        FROM opportunities o JOIN warehouses w USING(warehouse_id)
        WHERE o.company_id=? AND opportunity_period='Upcoming'
        ORDER BY o.start_datetime, o.opportunity_id""", (owner(db, uid),))]


def _published(db, cid, oid):
    row = db.execute("""SELECT * FROM opportunities WHERE company_id=? AND opportunity_id=?
        AND status='Published' AND opportunity_period='Upcoming'""", (cid, oid)).fetchone()
    if not row:
        raise ValueError("This listing is unavailable or no longer published.")
    return row


def publish(db, uid, wid, day, shift, hours, pay, fixed, orders, bonus, threshold,
            required, vacancies, distance, oid=None):
    if day < DEMO_DATE or shift not in SHIFT_HOURS or hours not in (4,5,6):
        raise ValueError("Choose a demo date and a 4–6 hour shift.")
    if not all(isinstance(n, int) for n in (required, vacancies, threshold, hours)):
        raise ValueError("Enter whole numbers for headcounts, orders and hours.")
    if not 1 <= vacancies <= required:
        raise ValueError("Open vacancies must be between one and the required headcount.")
    if not all(math.isfinite(n) and n >= 0 for n in (pay, fixed, orders, bonus, distance)):
        raise ValueError("Terms must be finite and nonnegative.")
    if not orders or not distance or not (pay or fixed):
        raise ValueError("Enter positive orders, distance and at least one base payment.")
    if threshold < 0 or bool(bonus) != bool(threshold):
        raise ValueError("Enter both a bonus and a positive order threshold, or set both to zero.")
    start = datetime.combine(day, datetime.min.time()).replace(hour=SHIFT_HOURS[shift][0])
    end = start + timedelta(hours=hours)
    with writing(db, uid) as cid:
        site = _site(db, cid, wid)
        values = (wid, site["area"], shift, str(start), str(end), hours, pay, fixed, orders,
                  bonus, threshold, required, vacancies, distance)
        if oid is None:
            oid = "O" + secrets.token_hex(8)
            db.execute("""INSERT INTO opportunities(warehouse_id,area,shift,start_datetime,end_datetime,
                shift_hours,payment_per_delivery,shift_payment,estimated_orders_per_hour,incentive_amount,
                incentive_threshold_orders,required_partners,available_vacancies,average_delivery_distance_km,
                company_id,opportunity_id,opportunity_period,status)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'Upcoming','Published')""", (*values,cid,oid))
        else:
            _published(db, cid, oid)
            if db.execute("""SELECT 1 FROM applications WHERE opportunity_id=?
                          AND status IN ('Pending','Accepted')""", (oid,)).fetchone():
                raise ValueError("Resolve pending applications first. Accepted terms cannot be changed.")
            db.execute("""UPDATE opportunities SET warehouse_id=?,area=?,shift=?,start_datetime=?,
                end_datetime=?,shift_hours=?,payment_per_delivery=?,shift_payment=?,estimated_orders_per_hour=?,
                incentive_amount=?,incentive_threshold_orders=?,required_partners=?,available_vacancies=?,
                average_delivery_distance_km=? WHERE company_id=? AND opportunity_id=?""", (*values,cid,oid))
    return oid


def close_listing(db, uid, oid):
    with writing(db, uid) as cid:
        _published(db, cid, oid)
        db.execute("UPDATE opportunities SET status='Closed',available_vacancies=0 WHERE opportunity_id=?", (oid,))
        _reject_pending(db, oid)


def _reject_pending(db, oid):
    db.execute("""UPDATE applications SET status='Rejected'
                  WHERE opportunity_id=? AND status='Pending'""", (oid,))


def applications(db, uid):
    return [dict(r) for r in db.execute("""SELECT a.application_id,a.opportunity_id,a.status,
        a.applied_at,p.partner_name,p.vehicle_type,p.experience_months,
        w.warehouse_name,o.start_datetime,o.shift,o.available_vacancies
        FROM applications a JOIN opportunities o USING(opportunity_id)
        JOIN warehouses w ON w.warehouse_id=o.warehouse_id JOIN partners p USING(partner_id)
        WHERE o.company_id=? ORDER BY a.applied_at DESC""", (owner(db, uid),))]


def review(db, uid, application_id, decision):
    if decision not in ("Accepted","Rejected"):
        raise ValueError("Invalid decision.")
    with writing(db, uid) as cid:
        application = db.execute("""SELECT * FROM applications
            WHERE application_id=? AND status='Pending'""", (application_id,)).fetchone()
        if not application:
            raise ValueError("Application unavailable or already reviewed.")
        oid = application["opportunity_id"]
        listing = _published(db, cid, oid)
        if decision == "Accepted":
            if db.execute("""SELECT 1 FROM partners JOIN users USING(user_id)
                WHERE partner_id=? AND active=0""", (application["partner_id"],)).fetchone():
                raise ValueError("Partner account suspended.")
            if db.execute("""SELECT 1 FROM applications a JOIN opportunities o USING(opportunity_id)
                WHERE a.partner_id=? AND a.status='Accepted' AND o.start_datetime<? AND o.end_datetime>?""",
                (application["partner_id"],listing["end_datetime"],listing["start_datetime"])).fetchone():
                raise ValueError("The partner already has an overlapping accepted shift.")
            remaining = listing["available_vacancies"] - 1
            db.execute("UPDATE opportunities SET available_vacancies=?,status=? WHERE opportunity_id=?",
                       (remaining, "Published" if remaining else "Filled", oid))
        db.execute("UPDATE applications SET status=? WHERE application_id=?", (decision,application_id))
        if decision == "Accepted" and not remaining:
            _reject_pending(db, oid)


def staffing_counts(db, sites, offers, *, demo=False):
    """Count distinct nearby partners and unfilled positions per pickup and shift."""
    from .config import OPEN_END
    from .database import records

    booked = set()
    if demo:
        people = list(records("delivery_partners"))
    else:
        people = db.execute("""SELECT p.partner_id,p.home_area,p.preferred_shift,
            p.maximum_travel_distance_km,p.location_consent,a.available_now,l.latitude,l.longitude
            FROM partners p JOIN partner_availability a USING(partner_id)
            LEFT JOIN users u ON u.user_id=p.user_id
            LEFT JOIN verification v ON v.user_id=p.user_id
            LEFT JOIN location_updates l ON p.location_consent=1 AND l.location_id=(
                SELECT MAX(location_id) FROM location_updates WHERE partner_id=p.partner_id)
            WHERE a.available_now=1 AND (p.user_id IS NULL OR u.active=1)
            AND (v.partner_status IS NULL OR v.partner_status='Approved')""").fetchall()
        booked = set(tuple(r) for r in db.execute("""SELECT a.partner_id,date(o.start_datetime),o.shift
            FROM applications a JOIN opportunities o USING(opportunity_id)
            WHERE a.status='Accepted'"""))
    candidates = []
    for p in people:
        if not p["available_now"]:
            continue
        point = AREA_CENTERS[p["home_area"]]
        if p["location_consent"] and p["latitude"] not in (None,""):
            point = float(p["latitude"]), float(p["longitude"])
        candidates.append((p["partner_id"],p["preferred_shift"],point,float(p["maximum_travel_distance_km"])))
    vacancies = {}
    for o in offers:
        if o["status"]=="Published":
            key = o["warehouse_id"],o["start_datetime"][:10],o["shift"]
            vacancies[key] = vacancies.get(key,0)+o["available_vacancies"]
    rows = []
    for site in sites:
        wid = site["warehouse_id"]
        nearby_ids = {shift:set() for shift in SHIFT_HOURS}
        for pid, shift, origin, limit in candidates:
            if geodesic(origin,(site["latitude"],site["longitude"])).km <= min(limit,site["required_radius_km"]):
                nearby_ids[shift].add(pid)
        for offset in range((OPEN_END-DEMO_DATE).days+1):
            day = (DEMO_DATE+timedelta(days=offset)).isoformat()
            for shift, ids in nearby_ids.items():
                rows.append(dict(site=wid,date=day,shift=shift,
                                 available=sum((pid,day,shift) not in booked for pid in ids),
                                 required=vacancies.get((wid,day,shift),0)))
    return rows
