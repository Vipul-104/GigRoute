"""Partner services. Resolve ownership from the authenticated session on every call."""
import math
import secrets
from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP

import pandas as pd
import joblib

from . import auth, recommendation
from .config import AREA_CENTERS, DEMO_DATE, SHIFT_HOURS, within_demo_bounds


def owner(db, uid):
    return auth.require_role(db, uid, "partner")["partner_id"]


@contextmanager
def writing(db, uid):
    with db:
        db.execute("BEGIN IMMEDIATE")
        yield owner(db, uid)


def profile(db, uid):
    row = db.execute("""SELECT p.*, a.available_now, l.latitude, l.longitude
        FROM partners p JOIN partner_availability a USING(partner_id)
        LEFT JOIN location_updates l ON p.location_consent=1 AND l.location_id=(
            SELECT MAX(location_id) FROM location_updates WHERE partner_id=p.partner_id)
        WHERE p.partner_id=?""", (owner(db, uid),)).fetchone()
    if row is None:
        raise ValueError("Missing partner profile.")
    result = dict(row)
    # SQLite stores flags as integers. The recommender requires explicit Booleans.
    for field in ("available_now", "location_consent"):
        result[field] = result[field] == 1
    return result


def update_profile(db, uid, name, home, area, shift, vehicle, months, minimum, limit, rate):
    if not 1 <= len(name.strip()) <= 80 or home not in AREA_CENTERS or area not in AREA_CENTERS:
        raise ValueError("Enter a name and supported areas.")
    if shift not in SHIFT_HOURS or vehicle not in auth.VEHICLES or not isinstance(months, int) or months < 0:
        raise ValueError("Check the shift, vehicle and experience.")
    if not all(math.isfinite(v) for v in (minimum, limit, rate)) or min(minimum, limit) <= 0 or rate < 0:
        raise ValueError("Enter positive earnings and distance, and a nonnegative operating cost.")
    if vehicle == "Bicycle" and rate != 0:
        raise ValueError("Set bicycle fuel cost to zero.")
    with writing(db, uid) as pid:
        if db.execute("""SELECT 1 FROM partners JOIN verification USING(user_id)
                        WHERE partner_id=? AND vehicle_type<>?""", (pid, vehicle)).fetchone():
            raise ValueError("Vehicle type must match the approved vehicle.")
        db.execute("""UPDATE partners SET partner_name=?,home_area=?,preferred_working_area=?,
            preferred_shift=?,vehicle_type=?,experience_months=?,minimum_expected_earnings=?,
            maximum_travel_distance_km=?,fuel_cost_per_km=? WHERE partner_id=?""",
            (name.strip(),home,area,shift,vehicle,months,minimum,limit,rate,pid))


def availability(db, uid, available, consent, point=None):
    if type(available) is not bool or type(consent) is not bool:
        raise ValueError("Availability and consent must be explicit.")
    if point is not None and (not consent or not within_demo_bounds(*point)):
        raise ValueError("Check location consent and Pune coordinates.")
    with writing(db, uid) as pid:
        db.execute("UPDATE partner_availability SET available_now=?,updated_at=CURRENT_TIMESTAMP WHERE partner_id=?",
                   (available,pid))
        # SQLite deletes saved locations on consent withdrawal.
        db.execute("UPDATE partners SET location_consent=? WHERE partner_id=?", (consent,pid))
        if point is not None:
            db.execute("""INSERT INTO location_updates(partner_id,latitude,longitude,is_simulated)
                          VALUES(?,?,?,1)""", (pid,*point))


def _open(db, pid):
    # Exclude previous applications and shifts conflicting with accepted work.
    offers = pd.read_sql_query("""SELECT o.*, c.user_id IS NOT NULL AS linked_account FROM opportunities o
        JOIN companies c USING(company_id) LEFT JOIN users u ON u.user_id=c.user_id
        WHERE o.status='Published' AND (c.user_id IS NULL OR u.active=1)
        AND NOT EXISTS (SELECT 1 FROM applications a JOIN opportunities other USING(opportunity_id)
            WHERE a.partner_id=? AND (a.opportunity_id=o.opportunity_id OR
            (a.status='Accepted' AND other.start_datetime<o.end_datetime AND other.end_datetime>o.start_datetime)))
        ORDER BY o.start_datetime,o.opportunity_id""",db,params=(pid,))
    sites = pd.read_sql_query("SELECT * FROM warehouses",db)
    companies = pd.read_sql_query("SELECT company_id,company_name,registration_status FROM companies",db)
    offers["linked_account"] = offers.linked_account.astype(bool)
    return recommendation.catalog(offers, sites, companies, as_of=DEMO_DATE)


def marketplace(db, uid, model=None):
    p = profile(db,uid)
    listings = _open(db,p["partner_id"])
    ranked = recommendation.recommend(p, listings, model=model)
    return listings.drop(columns=["latitude","longitude"]), ranked


def apply(db, uid, oid, model=None):
    if model is None:
        from .intelligence import PAY
        model = joblib.load(PAY)
    with writing(db, uid) as pid:
        p = profile(db, uid)
        offers = _open(db,pid)
        selected = offers.loc[offers.opportunity_id.eq(oid)]
        if recommendation.nearby(p,selected).empty:
            raise ValueError("Check availability, distance, previous applications and shift conflicts.")
        forecast = recommendation.with_earnings(p, selected, model).iloc[0]
        aid = db.execute("INSERT INTO applications(opportunity_id,partner_id) VALUES(?,?)",
                         (oid,pid)).lastrowid
        db.execute("INSERT INTO pay_forecasts(application_id,take_home,model_name) VALUES(?,?,?)",
                   (aid, float(forecast.estimated_take_home), model.get("name","shift_pay")))
        return aid


def applications(db, uid):
    return [dict(r) for r in db.execute("""SELECT a.application_id,a.opportunity_id,a.status,
        a.applied_at,c.company_name,w.warehouse_name,o.warehouse_id,o.area,o.start_datetime,o.end_datetime,o.shift,
        o.company_id,o.shift_hours,o.estimated_orders_per_hour,o.average_delivery_distance_km,
        o.payment_per_delivery,o.shift_payment,o.incentive_amount,o.incentive_threshold_orders,
        e.earning_record_id,d.started_at FROM applications a JOIN opportunities o USING(opportunity_id)
        LEFT JOIN delivery_starts d USING(application_id)
        JOIN companies c ON c.company_id=o.company_id JOIN warehouses w ON w.warehouse_id=o.warehouse_id
        LEFT JOIN earnings_logs e ON e.partner_id=a.partner_id AND e.opportunity_id=a.opportunity_id
        WHERE a.partner_id=? ORDER BY a.application_id DESC""", (owner(db,uid),))]


def start_delivery(db, uid, aid):
    """Start a simulated shift only once, keeping its acceptance and vacancy intact."""
    with writing(db, uid) as pid:
        result = db.execute("""INSERT INTO delivery_starts(application_id)
            SELECT a.application_id FROM applications a
            WHERE a.application_id=? AND a.partner_id=? AND a.status='Accepted'
            AND NOT EXISTS (SELECT 1 FROM earnings_logs e WHERE e.partner_id=a.partner_id
                            AND e.opportunity_id=a.opportunity_id)
            AND NOT EXISTS (SELECT 1 FROM delivery_starts d WHERE d.application_id=a.application_id)""",
            (aid, pid))
        if not result.rowcount:
            raise ValueError("Choose your own accepted shift that has not started or finished.")


def withdraw(db, uid, aid):
    with writing(db, uid) as pid:
        result = db.execute("""UPDATE applications SET status='Withdrawn'
            WHERE partner_id=? AND application_id=? AND status='Pending'""", (pid,aid))
        if not result.rowcount:
            raise ValueError("Only your pending applications can be withdrawn.")


def money(number):
    return Decimal(str(number)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def log_shift(db, uid, aid, deliveries, distance, bonus, fuel, other, *, completed):
    """Explicit simulated completion since the demo clock stays at DEMO_DATE."""
    if completed is not True:
        raise ValueError("Confirm that you completed this simulated shift.")
    if not isinstance(deliveries,int) or deliveries < 0 or not all(
            math.isfinite(x) and x >= 0 for x in (distance,bonus,fuel,other)):
        raise ValueError("Enter nonnegative deliveries, distance, incentive and expenses.")
    with writing(db,uid) as pid:
        row = db.execute("""SELECT o.* FROM applications a JOIN opportunities o USING(opportunity_id)
            WHERE a.partner_id=? AND a.application_id=? AND a.status='Accepted' AND NOT EXISTS
            (SELECT 1 FROM earnings_logs e WHERE e.partner_id=a.partner_id AND e.opportunity_id=a.opportunity_id)""",
            (pid,aid)).fetchone()
        if row is None:
            raise ValueError("Choose your own accepted shift without a previous report.")
        gross = money(deliveries * Decimal(str(row["payment_per_delivery"])) + money(bonus))
        net = gross - money(fuel) - money(other)
        total = net + money(row["shift_payment"])
        db.execute("""INSERT INTO earnings_logs(earning_record_id,partner_id,opportunity_id,earning_date,
            source,completed_deliveries,incentive_earned,total_distance_km,gross_earnings,fuel_expense,
            other_expenses,net_earnings,total_net_earnings,is_simulated)
            VALUES(?,?,?,?,'self_reported',?,?,?,?,?,?,?,?,1)""",
            ("E"+secrets.token_hex(8),pid,row["opportunity_id"],row["start_datetime"][:10],deliveries,
             float(money(bonus)),distance,float(gross),float(money(fuel)),float(money(other)),float(net),float(total)))
    return float(total)


def earnings(db, uid):
    return pd.read_sql_query("""SELECT e.earning_date,c.company_name,e.opportunity_id,e.completed_deliveries,
        e.incentive_earned,e.total_distance_km,e.gross_earnings,o.shift_payment,e.fuel_expense,
        e.other_expenses,e.net_earnings,e.total_net_earnings FROM earnings_logs e
        JOIN opportunities o USING(opportunity_id) JOIN companies c ON c.company_id=o.company_id
        WHERE e.partner_id=? AND e.source='self_reported' ORDER BY e.earning_date,e.earning_record_id""",
        db,params=(owner(db,uid),))
