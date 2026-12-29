"""Registration evidence for Google-authenticated applicants."""
import io
import re
import secrets
import time

from PIL import Image

from . import auth


def identity(claims):
    email = (claims.get("email") or "").lower()
    subject = claims.get("sub")
    if (claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
            or not isinstance(subject, str) or not subject):
        raise ValueError("Google sign-in could not be confirmed. Please try again.")
    expiry = claims.get("exp")
    if type(expiry) not in (int, float) or not expiry > time.time():
        raise ValueError("Your Google session has expired or is missing an expiry time. Sign in again to continue.")
    if claims.get("email_verified") is not True or not re.fullmatch(r"[^@\s]+@gmail\.com", email):
        raise ValueError("Choose a verified @gmail.com account to use GigRoute.")
    return subject, email


def document(data, pdf=False):
    if not isinstance(data, bytes) or not 0 < len(data) <= 5 * 1024**2:
        raise ValueError("Each required file must be 5 MB or smaller.")
    if pdf and data.startswith(b"%PDF-") and b"%%EOF" in data[-1024:]:
        return data
    try:
        with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as image:
            if image.width * image.height > 25000000:
                raise ValueError("Choose an image under 25 megapixels.")
            image.load()
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid file. Use JPEG or PNG, or PDF for the licence.") from exc
    return data


def submit(db, claims, role, name, address, gps, *, gstin="", licence_number="",
           licence=None, registration="", vehicle_age=None, photo=None, **profile):
    subject, email = identity(claims)
    if not address.strip() or len(address) > 300:
        raise ValueError("Enter your address.")
    if (not isinstance(gps, list) or len(gps) != 2
            or not all(type(v) in (int, float) for v in gps)
            or not (-90 <= gps[0] <= 90 and -180 <= gps[1] <= 180)):
        raise ValueError("Allow location access and capture your location.")
    status = None
    if role == "company":
        gstin = gstin.strip().upper()
        if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", gstin):
            raise ValueError("Enter a 15-character GSTIN in the correct format.")
    elif role == "partner":
        status = "Pending"
        if type(vehicle_age) is not int or vehicle_age < 0:
            raise ValueError("Enter vehicle age in completed years.")
        if profile.get("vehicle_type") != "Bicycle":
            if not licence_number.strip() or not registration.strip():
                raise ValueError("Enter the licence and vehicle registration numbers.")
            document(licence, pdf=True)
        document(photo)
    evidence = (subject, address.strip(), *gps, gstin or None, licence_number.strip(),
                licence, registration.strip(), vehicle_age, photo, status)
    return auth.register(db, email, secrets.token_urlsafe(32), role, name,
                         evidence=evidence, **profile)


def review_partner(db, admin_id, uid, decision):
    if decision not in ("Approved", "Rejected"):
        raise ValueError("Invalid decision.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        auth.require_role(db, admin_id, "admin")
        if not db.execute("""UPDATE verification SET partner_status=?
                WHERE user_id=? AND partner_status='Pending'""", (decision, uid)).rowcount:
            raise ValueError("Registration already reviewed or missing.")
