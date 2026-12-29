"""Verified Google access and application evidence for the local dashboard."""
import secrets
import time
import tomllib
from contextlib import closing

from authlib.integrations.starlette_client import OAuth
from authlib.integrations.base_client.errors import OAuthError
from fastapi import HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from httpx import HTTPError
from starlette.middleware.sessions import SessionMiddleware

from . import auth, database, verification

REG_COOKIE = "gr_registration"
registrations = {}


def settings():
    path = database.ROOT / ".streamlit" / "secrets.toml"
    if not path.is_file():
        return {}
    with path.open("rb") as stream:
        return tomllib.load(stream).get("auth", {})


def pending(request):
    claims = registrations.get(request.cookies.get(REG_COOKIE))
    if claims and claims["exp"] > time.time():
        return claims
    return None


def discard(request, response):
    registrations.pop(request.cookies.get(REG_COOKIE), None)
    response.delete_cookie(REG_COOKIE, path="/api")


def install(app, issue):
    config = settings()
    oauth = OAuth()
    oauth.register("google", client_id=config.get("client_id"), client_secret=config.get("client_secret"),
                       server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                       client_kwargs={"scope":"openid email profile", "code_challenge_method":"S256"})
    app.state.google = oauth.google
    app.add_middleware(SessionMiddleware, secret_key=secrets.token_urlsafe(48),
                       session_cookie="gr_oauth", same_site="lax", max_age=600)

    @app.get("/api/google")
    async def google(request: Request):
        if not config.get("client_id") or not config.get("client_secret"):
            return RedirectResponse("/?access=setup")
        callback = config.get("redirect_uri", "http://127.0.0.1:8501/oauth2callback")
        if callback not in ("http://127.0.0.1:8501/oauth2callback", "http://127.0.0.1:8000/oauth2callback"):
            return RedirectResponse("/?access=setup")
        if request.url.hostname == "localhost":
            return RedirectResponse("http://127.0.0.1:8000/api/google")
        try:
            return await oauth.google.authorize_redirect(request, callback)
        except (OAuthError, HTTPError, ValueError):
            return RedirectResponse("/?access=failed")

    @app.get("/oauth2callback")
    async def callback(request: Request):
        try:
            token = await app.state.google.authorize_access_token(request)
            claims = token.get("userinfo") or {}
            subject, email = verification.identity(claims)
        except (OAuthError, HTTPError, ValueError, KeyError):
            return RedirectResponse("/?access=failed")
        with closing(database.connect()) as db:
            user = db.execute("SELECT user_id FROM verification WHERE google_id=?", (subject,)).fetchone()
            response = RedirectResponse("/", status_code=303)
            discard(request, response)
            if user:
                if not auth.account(db, user[0]):
                    return RedirectResponse("/?access=inactive")
                issue(request, response, user[0], claims["exp"])
            elif db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                return RedirectResponse("/?access=existing")
            else:
                key = secrets.token_urlsafe(32)
                for old, item in list(registrations.items()):
                    if item["exp"] <= time.time():
                        registrations.pop(old, None)
                registrations[key] = {k: claims[k] for k in ("sub","exp","iss","email","email_verified")}
                registrations[key]["exp"] = min(claims["exp"],time.time()+1800)
                response.set_cookie(REG_COOKIE, key, max_age=1800, path="/api", httponly=True, samesite="lax")
            return response

    @app.post("/api/register")
    async def register(request: Request, response: Response):
        claims = pending(request)
        if not claims:
            raise HTTPException(401, "Sign in with Google again to register.")
        async with request.form(max_files=2, max_fields=24, max_part_size=8192) as form:
            role = form.get("role")
            try:
                point = [float(form["lat"]), float(form["lon"])]
                if role == "partner":
                    fields = dict(home_area=form["home_area"], preferred_working_area=form["preferred_working_area"],
                                  preferred_shift=form["preferred_shift"], vehicle_type=form["vehicle_type"],
                                  minimum_expected_earnings=float(form["minimum_expected_earnings"]),
                                  maximum_travel_distance_km=float(form["maximum_travel_distance_km"]),
                                  fuel_cost_per_km=float(form["fuel_cost_per_km"]), vehicle_age=int(form["vehicle_age"]))
                    if fields["vehicle_type"] != "Bicycle":
                        fields.update(licence_number=form["licence_number"], registration=form["registration"])
                    for key in (["photo"] if fields["vehicle_type"]=="Bicycle" else ["photo","licence"]):
                        fields[key] = await form[key].read(5*1024**2+1)
                elif role == "company":
                    fields = dict(company_type=form["company_type"], gstin=form["gstin"])
                else:
                    raise KeyError
                name, address = form["name"], form["address"]
            except (ValueError, KeyError, TypeError, AttributeError):
                raise ValueError("Complete all registration fields and capture your location.")
            with closing(database.connect()) as db:
                uid = verification.submit(db, claims, role, name, address, point, **fields)
        discard(request, response)
        issue(request, response, uid, claims["exp"])
        return {"ok": True}
