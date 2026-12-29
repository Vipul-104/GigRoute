"""Account services. Run python -m gigroute.auth to provision the first admin locally."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
from contextlib import closing
from getpass import getpass

from .config import AREA_CENTERS, SHIFT_HOURS
from .database import connect, initialize

ROUNDS = 600_000
VEHICLES = ("Bicycle", "Motorcycle", "Scooter", "Electric scooter")
TYPES = ("Grocery", "Food", "Courier")


def password_hash(password):
    if not 15 <= len(password) <= 128 or not password.strip():
        raise ValueError("Use a password of 15 to 128 characters.")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ROUNDS)
    return f"pbkdf2_sha256${ROUNDS}${salt.hex()}${digest.hex()}"


def matches(password, encoded):
    algorithm, rounds, salt, expected = encoded.split("$")
    if algorithm != "pbkdf2_sha256" or len(password) > 128:
        return False
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds))
    return hmac.compare_digest(actual, bytes.fromhex(expected))


def _create(db, email, password, role):
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("Enter a valid email address.")
    try:
        return db.execute("INSERT INTO users(email,password_hash,role) VALUES(?,?,?)",
                          (email, password_hash(password), role)).lastrowid
    except sqlite3.IntegrityError as exc:
        raise ValueError("Could not register that account.") from exc


def register(db, email, password, role, name, *, evidence=None, **profile):
    if role not in ("partner", "company"):
        raise ValueError("Choose partner or company.")
    if not 1 <= len(name.strip()) <= 80:
        raise ValueError("Enter a name up to 80 characters.")
    with db:
        user = _create(db, email, password, role)
        suffix = secrets.token_hex(8)
        if role == "company":
            if profile.get("company_type") not in TYPES:
                raise ValueError("Choose a company type.")
            db.execute("""INSERT INTO companies(company_id,user_id,company_name,company_type)
                          VALUES (?,?,?,?)""", ("C"+suffix, user, name.strip(), profile["company_type"]))
        else:
            home, vehicle = profile.get("home_area"), profile.get("vehicle_type")
            area = profile.get("preferred_working_area", home)
            shift = profile.get("preferred_shift")
            if (home not in AREA_CENTERS or area not in AREA_CENTERS
                    or vehicle not in VEHICLES or shift not in SHIFT_HOURS):
                raise ValueError("Check areas, vehicle and shift.")
            target = float(profile.get("minimum_expected_earnings", 0))
            limit = float(profile.get("maximum_travel_distance_km", 0))
            rate = float(profile.get("fuel_cost_per_km", -1))
            if not (0 < target < float("inf") and 0 < limit < float("inf")
                    and 0 <= rate < float("inf") and (vehicle != "Bicycle" or rate == 0)):
                raise ValueError("Check expected pay, travel distance and vehicle cost.")
            pid = "P"+suffix
            db.execute("""INSERT INTO partners(partner_id,user_id,partner_name,home_area,
                preferred_working_area,vehicle_type,preferred_shift,minimum_expected_earnings,
                maximum_travel_distance_km,fuel_cost_per_km) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (pid, user, name.strip(), home, area, vehicle, shift, target, limit, rate))
            db.execute("INSERT INTO partner_availability(partner_id) VALUES(?)", (pid,))
        if evidence is not None:
            db.execute("""INSERT INTO verification(user_id,google_id,address,latitude,longitude,
                gstin,licence_number,licence,registration,vehicle_age,photo,partner_status)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""", (user, *evidence))
    return user


def bootstrap_admin(db, email, password):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            raise ValueError("An administrator already exists.")
        return _create(db, email, password, "admin")


def login(db, email, password):
    row = db.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
    if row is None:
        hashlib.pbkdf2_hmac("sha256", password[:128].encode(), bytes(16), ROUNDS)
        return None
    valid = matches(password, row["password_hash"])
    now = int(time.time())
    with db:
        if not valid:
            db.execute("""UPDATE users SET
                locked_until=CASE WHEN failed_attempts>=4 THEN ? ELSE 0 END,
                failed_attempts=(failed_attempts+1)%5
                WHERE user_id=? AND locked_until<=?""", (now+300, row["user_id"], now))
            return None
        result = db.execute("""UPDATE users SET failed_attempts=0,locked_until=0
            WHERE user_id=? AND active=1 AND locked_until<=? AND password_hash=?""",
            (row["user_id"], now, row["password_hash"]))
        return row["user_id"] if result.rowcount else None


def account(db, user_id):
    """Only accept a user ID from authenticated server-side session state."""
    return db.execute("""SELECT u.user_id,u.email,u.role,c.company_id,c.company_name,
        COALESCE(v.partner_status,c.registration_status) AS registration_status,p.partner_id,p.partner_name FROM users u
        LEFT JOIN verification v ON v.user_id=u.user_id
        LEFT JOIN partners p ON p.user_id=u.user_id AND u.role='partner'
        LEFT JOIN companies c ON c.user_id=u.user_id AND u.role='company'
        WHERE u.user_id=? AND u.active=1""", (user_id,)).fetchone()


def require_role(db, user_id, role):
    row = account(db, user_id)
    if (not row or row["role"] != role or
            (role == "company" and row["registration_status"] != "Approved") or
            (role == "partner" and (not row["partner_id"] or row["registration_status"] not in (None, "Approved")))):
        raise PermissionError("Access denied")
    return row


def review_company(db, user_id, company_id, decision):
    if decision not in ("Approved", "Rejected"):
        raise ValueError("Invalid review decision")
    with db:
        db.execute("BEGIN IMMEDIATE")
        require_role(db, user_id, "admin")
        updated = db.execute("""UPDATE companies SET registration_status=?
            WHERE company_id=? AND registration_status='Pending'""", (decision, company_id))
        if not updated.rowcount:
            raise ValueError("Registration already reviewed or missing.")


if __name__ == "__main__":
    initialize()
    email = input("First administrator email: ")
    password = getpass("Password (15 to 128 characters): ")
    if password != getpass("Repeat password: "):
        raise SystemExit("Passwords differ.")
    with closing(connect()) as db:
        try:
            bootstrap_admin(db, email, password)
        except ValueError as error:
            raise SystemExit(str(error))
    print("Administrator created.")
