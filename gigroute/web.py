"""Local, same-origin API for the GigRoute Next.js export."""
import json
import secrets
import time
from contextlib import asynccontextmanager, closing
from datetime import date
from functools import lru_cache
from threading import Lock
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import admin, auth, company, database, demand, intelligence, partner, planner, recommendation, roads
from . import web_identity, verification, demo_companies
from .config import within_demo_bounds, AREA_CENTERS, DEMO_DATE, OPEN_END, SHIFT_HOURS
from .earnings_prediction import estimate
from .workforce_prediction import forecast

sessions = {}
lock = Lock()
COOKIE = "gr_web"
TTL = 8 * 3600


@asynccontextmanager
async def lifespan(app):
    database.initialize()
    yield
    sessions.clear()
    web_identity.registrations.clear()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def local(request: Request, call_next):
    if request.method == "POST" and (request.headers.get("x-gigroute") != "web" or
            request.headers.get("origin", str(request.base_url).rstrip("/")) != str(request.base_url).rstrip("/")):
        return JSONResponse({"detail": "Use the local GigRoute dashboard."}, status_code=403)
    if request.url.path=="/api/register" and int(request.headers.get("content-length","0")) > 11*1024**2:
        return JSONResponse({"detail":"Use files up to 5 MB each."},status_code=413)
    result = await call_next(request)
    if request.url.path.startswith("/api/") or request.url.path=="/oauth2callback":
        result.headers["Cache-Control"] = "no-store"
    result.headers["Referrer-Policy"] = "no-referrer" if request.url.path=="/oauth2callback" else "strict-origin-when-cross-origin"
    result.headers["X-Frame-Options"] = "DENY"
    return result


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(PermissionError)
async def forbidden(request, exc):
    return JSONResponse({"detail": "This account cannot perform that action."}, status_code=403)


class Login(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=128)


def account(db, request):
    with lock:
        uid, expiry = sessions.get(request.cookies.get(COOKIE), (None, 0))
    user = auth.account(db, uid) if expiry > time.time() else None
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    return user


@app.post("/api/login")
def login(body: Login, request: Request, response: Response):
    with closing(database.connect()) as db:
        uid = auth.login(db, body.email, body.password)
        if not uid:
            raise HTTPException(401, "Sign-in failed. Check your details or retry in five minutes.")
    web_identity.discard(request,response)
    issue(request,response,uid)
    return {"ok":True}


def issue(request,response,uid,expires=None):
    token = secrets.token_urlsafe(32)
    with lock:
        sessions.pop(request.cookies.get(COOKIE), None)
        for old in [k for k, (_, expiry) in sessions.items() if expiry <= time.time()]:
            sessions.pop(old)
        sessions[token] = (uid, min(time.time()+TTL, expires or float("inf")))
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=TTL, path="/api")


web_identity.install(app,issue)


@app.post("/api/logout")
def logout(request: Request, response: Response):
    with lock:
        sessions.pop(request.cookies.get(COOKIE), None)
    web_identity.discard(request,response)
    response.delete_cookie(COOKIE, path="/api")
    return {"ok": True}


def records(df):
    return json.loads(df.to_json(orient="records", date_format="iso"))


@lru_cache
def earnings_model():
    return joblib.load(intelligence.PAY)


@lru_cache
def outlook():
    bundle = joblib.load(demand.MODEL)
    supply = forecast(pd.read_csv(database.DATA / "workforce_history.csv"), DEMO_DATE, 14)
    frame = demand.staffing(bundle["forecast"], supply, bundle["capacity"])
    frame = frame.merge(supply[["date","area","shift","low_supply","high_supply"]],on=["date","area","shift"],validate="one_to_one")
    frame["date"] = frame.date.dt.strftime("%Y-%m-%d")
    supply["date"] = supply.date.dt.strftime("%Y-%m-%d")
    return dict(supplyGrid=records(supply),forecast=records(frame), capacity=bundle["capacity"], error=bundle["test_mae"])


@lru_cache
def sample():
    people, listings = recommendation.load_data()
    profile = people.iloc[0].to_dict()
    profile.update(available_now=True, location_consent=False)
    ranked = recommendation.recommend(profile, listings, model=earnings_model())
    sites = pd.read_csv(database.DATA / "warehouses.csv")
    return profile, ranked, sites


def partner_data(db, uid):
    if uid is None:
        p, ranked, sites = sample()
        apps, logs = [], []
    else:
        p = partner.profile(db, uid)
        _, ranked = partner.marketplace(db, uid, earnings_model())
        sites = pd.read_sql_query("SELECT warehouse_id,latitude,longitude FROM warehouses", db)
        apps, logs = partner.applications(db, uid), records(partner.earnings(db, uid))
    reported = {r["opportunity_id"]: r["total_net_earnings"] for r in logs}
    accepted = [a for a in apps if a["status"] == "Accepted"]
    if accepted:
        amounts = estimate(pd.DataFrame(accepted), p["fuel_cost_per_km"], earnings_model())
        for a, value in zip(accepted, amounts.estimated_take_home):
            a["estimated_take_home"] = reported.get(a["opportunity_id"], float(value))
    coords = {s.warehouse_id: (s.latitude, s.longitude) for s in sites.itertuples()}
    offers = records(ranked)
    for row in offers + accepted:
        row["point"] = coords[row["warehouse_id"]]
    start, source = recommendation.origin(p)
    return dict(profile={} if uid is None else p, name=p["partner_name"], available=p["available_now"], minimum=p["minimum_expected_earnings"],
                limit=p["maximum_travel_distance_km"],rate=p["fuel_cost_per_km"], start=start, source=source, offers=offers, apps=apps, logs=logs)


def market_grid(db, cid, demo):
    """Compare full headcounts with area supply, without disclosing competitor listings."""
    if demo:
        offers = pd.read_csv(database.DATA / "opportunities.csv")
        companies = pd.read_csv(database.DATA / "companies.csv")
        offers = offers[offers.company_id.isin(companies.loc[companies.registration_status.eq("Approved"),"company_id"])]
    else:
        offers = pd.read_sql_query("""SELECT o.company_id,o.area,o.shift,o.start_datetime,
            o.required_partners,o.available_vacancies,o.opportunity_period,o.status
            FROM opportunities o JOIN companies c USING(company_id) LEFT JOIN users u ON u.user_id=c.user_id
            WHERE c.registration_status='Approved' AND (c.user_id IS NULL OR u.active=1)
            AND o.opportunity_period='Upcoming' AND o.status IN ('Published','Filled')""", db)
    offers = offers.loc[offers.opportunity_period.eq("Upcoming") & offers.status.isin(["Published","Filled"])].copy()
    offers["date"] = offers.start_datetime.str[:10]
    ours = offers.company_id.eq(cid)
    offers["own"] = offers.required_partners.where(ours,0)
    offers["others"] = offers.required_partners.where(~ours,0)
    offers["ownOpen"] = offers.available_vacancies.where(ours,0)
    keys = ["date","area","shift"]
    counts = ["own","others","ownOpen","available_vacancies"]
    grouped = offers.groupby(keys,as_index=False)[counts].sum()
    grid = pd.DataFrame(outlook()["supplyGrid"]).merge(grouped,on=keys,how="left",validate="one_to_one")
    grid[counts] = grid[counts].fillna(0).astype(int)
    return records(grid)


@app.get("/api/workspace")
def workspace(request: Request, demo: Literal["partner","company"] | None = None, managed: str = ""):
    with closing(database.connect()) as db:
        pending = web_identity.pending(request)
        if pending and not demo:
            return dict(role="registration", name=pending["email"], areas=AREA_CENTERS)
        if demo:
            role, uid = demo, None
        else:
            user = account(db, request)
            role, uid = user["role"], user["user_id"]
            if user["registration_status"] not in (None, "Approved"):
                return dict(role=role, status=user["registration_status"])
            auth.require_role(db, uid, role)
        base = dict(role=role, demo=bool(demo), areas=AREA_CENTERS, first=DEMO_DATE, last=OPEN_END)
        if role == "partner":
            return dict(**base, **partner_data(db, uid), **outlook())
        if role == "company":
            if demo:
                _, _, sites = sample()
                _, listings = recommendation.load_data()
                cid = listings.iloc[0].company_id
                data = dict(name=listings.iloc[0].company_name, sites=records(sites[sites.company_id==cid]),
                            offers=records(listings[listings.company_id==cid]), apps=[])
            else:
                choices = [dict(row) for row in demo_companies.choices(db, uid)]
                if managed:
                    uid = demo_companies.Workspace(uid, managed)
                profile = company.profile(db, uid)
                cid = profile["company_id"]
                data = dict(name=profile["company_name"], profile=profile, managed=managed, choices=choices,
                            sites=company.sites(db,uid),
                            offers=company.listings(db,uid), apps=company.applications(db,uid))
            data["staffing"] = company.staffing_counts(db,data["sites"],data["offers"],demo=bool(demo))
            return {**base, **data, **outlook(), "supplyGrid":market_grid(db,cid,demo)}
        scores = pd.read_csv(database.ROOT / "docs/intelligence/evaluation.csv")
        active = scores.set_index(["task","version"])
        return dict(**base, name="Administration", **administration(db,uid), counts=admin.overview(db,uid),
                    reports=records(admin.pay_errors(db, uid)), pay=active.loc[("pay","selected"),"MAE"],
                    supply=active.loc[("supply","deployed"),"MAE"], error=outlook()["error"],
                    apps=records(admin.records(db,uid,"Applications")),
                    offers=records(admin.records(db,uid,"Opportunities")))


class Plan(BaseModel):
    day: date
    target: int = Field(ge=1, le=1000000)
    hours: int = Field(ge=1, le=24)
    start: int = Field(ge=0, le=23)
    end: int = Field(ge=1, le=24)
    gap: int = Field(ge=0, le=180)
    exclude: list[str] = []
    road: bool = False
    demo: bool = False


@app.post("/api/plan")
def daily(body: Plan, request: Request):
    if not DEMO_DATE <= body.day <= OPEN_END or body.start >= body.end:
        raise ValueError("Choose a valid demo day and working window.")
    with closing(database.connect()) as db:
        uid = None if body.demo else account(db,request)["user_id"]
        data = partner_data(db, uid)
    def today(r):
        return r["start_datetime"][:10] == body.day.isoformat()
    accepted = [a for a in data["apps"] if a["status"]=="Accepted" and today(a)]
    available = [r for r in data["offers"] if today(r) and r["opportunity_id"] not in body.exclude]
    args = ([planner.shift(a, "Reported" if a["earning_record_id"] else "Accepted") for a in accepted],
            [planner.shift(r) for r in available], body.target*100, body.hours*60,
            body.start*60, body.end*60, body.gap)
    sites = {r["opportunity_id"]: r["point"] for r in accepted+available}
    legs = []
    comparisons = []
    if body.road and sites:
        start = data["start"]
        points = list(dict.fromkeys([start, *sites.values()]))
        routes = roads.matrix(points) if len(points)>1 else {(start,start): roads.Leg(0,0)}
        if not routes:
            raise ValueError("Road estimates unavailable. Retry or use a shift-only plan.")
        chosen, legs, warning = roads.choose(*args, routes, sites, start, data["rate"])
        for s in args[1]:
            leg = routes.get((start,sites[s.oid]))
            if leg:
                comparisons.append(dict(company=s.company, site=s.site, start=s.start, km=leg.km,
                                        minutes=leg.minutes, net=(s.pay-leg.cost(data["rate"]))/100))
    else:
        chosen, warning = planner.optimise(*args)
    cost = sum(l.cost(data["rate"]) for l in legs)
    elapsed = chosen[-1].end-chosen[0].start+(legs[0].minutes if legs else 0) if chosen else 0
    return dict(shifts=chosen, legs=legs, points=[data["start"], *[sites[s.oid] for s in chosen]],
                total=(sum(s.pay for s in chosen)-cost)/100, cost=cost/100, elapsed=elapsed,
                warning=warning, comparisons=comparisons)


@app.get("/api/deliveries")
def deliveries(request: Request):
    with closing(database.connect()) as db:
        uid = account(db,request)["user_id"]
        return [[a["application_id"], a["status"], a["started_at"], a["earning_record_id"]]
                for a in partner.applications(db, uid)]


class Action(BaseModel):
    action: Literal["available","apply","start","withdraw","accept","reject","record","publish","site","close","moderate",
                    "profile","business","location","account","review","provision","link","password"]
    managed: str = ""
    name: str = ""
    category: str = ""
    home: str = ""
    vehicle: str = ""
    months: int = 0
    minimum: float = 0
    limit: float = 0
    rate: float = 0
    consent: bool = False
    target: int | None = None
    cid: str = ""
    decision: Literal["Approved","Rejected"] = "Rejected"
    password: str = Field(default="", max_length=128)
    wid: str = ""
    oid: str = ""
    aid: int = 0
    available: bool = False
    deliveries: int = 0
    distance: float = 0
    bonus: float = 0
    fuel: float = 0
    other: float = 0
    completed: bool = False
    site: str = ""
    area: str = ""
    lat: float = 0
    lon: float = 0
    radius: float = 2
    day: date = DEMO_DATE
    shift: str = "Morning"
    hours: int = 6
    pay: float = 0
    fixed: float = 0
    orders: float = 0
    threshold: int = 0
    required: int = 1
    vacancies: int = 1


@app.post("/api/action")
def action(body: Action, request: Request):
    with closing(database.connect()) as db:
        uid = account(db,request)["user_id"]
        if body.managed:
            actor_role = auth.account(db,uid)["role"]
            if actor_role != "company" and not (actor_role=="admin" and body.action in ("accept","reject")):
                raise PermissionError
            if body.action not in ("site","publish","business","close","accept","reject"):
                raise PermissionError
            uid = demo_companies.Workspace(uid, body.managed)
        match body.action:
            case "profile":
                partner.update_profile(db,uid,body.name,body.home,body.area,body.shift,body.vehicle,
                                       body.months,body.minimum,body.limit,body.rate)
            case "business":
                company.update_profile(db,uid,body.name,body.category)
            case "location":
                p = partner.profile(db,uid)
                partner.availability(db,uid,p["available_now"],body.consent,
                                     (body.lat,body.lon) if body.consent else None)
            case "account":
                admin.set_active(db,uid,body.target,body.available)
            case "review":
                if body.cid:
                    auth.review_company(db,uid,body.cid,body.decision)
                else:
                    verification.review_partner(db,uid,body.target,body.decision)
            case "provision":
                demo_companies.provision(db,uid)
            case "link":
                demo_companies.link(db,uid,body.cid,body.target)
            case "password":
                demo_companies.set_password(db,uid,body.cid,body.password)
            case "available":
                profile = partner.profile(db,uid)
                partner.availability(db,uid,body.available,profile["location_consent"])
            case "apply":
                partner.apply(db,uid,body.oid,earnings_model())
            case "start":
                partner.start_delivery(db,uid,body.aid)
            case "withdraw":
                partner.withdraw(db,uid,body.aid)
            case "accept" | "reject":
                company.review(db,uid,body.aid,"Accepted" if body.action=="accept" else "Rejected")
            case "record":
                partner.log_shift(db,uid,body.aid,body.deliveries,body.distance,body.bonus,
                                  body.fuel,body.other,completed=body.completed)
            case "publish":
                company.publish(db,uid,body.site,body.day,body.shift,body.hours,body.pay,body.fixed,
                                body.orders,body.bonus,body.threshold,body.required,body.vacancies,body.distance,body.oid or None)
            case "site":
                company.save_site(db,uid,body.site,body.area,body.lat,body.lon,body.radius,body.wid or None)
            case "close":
                company.close_listing(db,uid,body.oid)
            case "moderate":
                admin.moderate(db,uid,body.oid)
    return {"ok": True}


def administration(db, uid):
    auth.require_role(db,uid,"admin")
    pending = db.execute("""SELECT u.user_id,u.email,c.company_id,coalesce(c.company_name,p.partner_name) name,
        coalesce(c.company_type,p.vehicle_type) category,v.address,v.latitude,v.longitude,v.gstin,v.vehicle_age,
        v.licence_number,v.registration,v.licence IS NOT NULL has_licence,v.photo IS NOT NULL has_photo
        FROM users u LEFT JOIN companies c USING(user_id) LEFT JOIN partners p USING(user_id)
        LEFT JOIN verification v ON v.user_id=u.user_id
        WHERE c.registration_status='Pending' OR v.partner_status='Pending'""")
    return dict(pending=[dict(row) for row in pending], managers=demo_companies.managers(db,uid),
                choices=[dict(row) for row in demo_companies.choices(db,uid)],
                companies=records(admin.records(db,uid,"Companies")),
                partners=records(admin.records(db,uid,"Partners")))


@app.get("/api/evidence/{target}/{kind}")
def evidence(request: Request, target:int, kind:Literal["photo","licence"]):
    with closing(database.connect()) as db:
        auth.require_role(db,account(db,request)["user_id"],"admin")
        row = db.execute("SELECT licence,photo FROM verification WHERE user_id=? AND partner_status='Pending'",
                         (target,)).fetchone()
        if not row or not row[kind]:
            raise HTTPException(404,"No pending document.")
        content = row[kind]
        ext = "pdf" if content.startswith(b"%PDF-") else "png" if content.startswith(b"\x89PNG") else "jpg"
        return Response(content,media_type="application/octet-stream",
                        headers={"Content-Disposition":f'attachment; filename="{kind}.{ext}"',
                                 "X-Content-Type-Options":"nosniff"})


@app.get("/api/nearby")
def nearby(request:Request, wid:str, radius:float, preferred:bool=False, managed:str=""):
    with closing(database.connect()) as db:
        uid = account(db,request)["user_id"]
        auth.require_role(db,uid,"company")
        if managed:
            uid = demo_companies.Workspace(uid,managed)
        return company.nearby(db,uid,wid,radius,preferred_only=preferred)


class Trip(BaseModel):
    start: tuple[float,float]
    end: tuple[float,float]


@app.post("/api/route")
def trip(body:Trip):
    if not all(within_demo_bounds(*pt) for pt in [body.start,body.end]):
        raise ValueError("Select a start and pickup in Pune.")
    result = roads.route(body.start,body.end)
    if not result:
        raise ValueError("Road route unavailable. Showing straight-line distance.")
    km,minutes,path = result
    return dict(km=km,minutes=minutes,path=path)


app.mount("/", StaticFiles(directory=database.ROOT/"frontend/out",html=True,check_dir=False), name="web")
