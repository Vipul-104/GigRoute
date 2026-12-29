"""Provision imported companies without changing their listings or applications."""
from contextlib import closing
from dataclasses import dataclass
import secrets

from . import auth, database


@dataclass(frozen=True)
class Workspace:
    actor: int
    company_id: str


def provision(db, admin_id):
    """Create a separate login for each still-unowned seed. Never adopt an existing email."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        auth.require_role(db, admin_id, "admin")
        for seed in database.records("companies"):
            cid = seed["company_id"]
            row = db.execute("""SELECT user_id FROM companies WHERE company_id=?
                AND is_simulated=1 AND registration_status='Approved'""", (cid,)).fetchone()
            if not row or row["user_id"] is not None:
                continue
            email = seed["company_name"].lower() + "@demo.gigroute.invalid"
            account = auth._create(db, email, secrets.token_urlsafe(32), "company")
            db.execute("UPDATE companies SET user_id=? WHERE company_id=?", (account, cid))
            db.execute("INSERT INTO demo_companies(company_id) VALUES(?)", (cid,))


def choices(db, actor):
    user = auth.account(db, actor)
    if not user or user["role"] not in ("admin", "company"):
        raise PermissionError("Access denied")
    auth.require_role(db, actor, user["role"])
    return db.execute("""SELECT c.company_id,c.company_name,d.manager_id,u.email,u.active,
        d.password_set,(SELECT count(*) FROM applications a JOIN opportunities o USING(opportunity_id)
        WHERE o.company_id=c.company_id AND a.status='Pending') pending
        FROM demo_companies d JOIN companies c USING(company_id) JOIN users u ON u.user_id=c.user_id
        WHERE ?='admin' OR (d.manager_id=? AND u.active=1 AND c.registration_status='Approved')
        ORDER BY pending DESC,c.company_name""", (user["role"], actor)).fetchall()


def resolve(db, workspace):
    if not any(r["company_id"] == workspace.company_id and r["active"]
               for r in choices(db, workspace.actor)):
        raise PermissionError("Company access is unavailable.")
    return workspace.company_id


def managers(db, admin_id):
    auth.require_role(db, admin_id, "admin")
    return {r["user_id"]: f"{r['company_name']} · {r['email']}" for r in db.execute("""
        SELECT c.company_name,u.user_id,u.email FROM companies c JOIN users u USING(user_id)
        WHERE u.active=1 AND u.role='company' AND c.registration_status='Approved'
        AND NOT EXISTS (SELECT 1 FROM demo_companies d WHERE d.company_id=c.company_id)
        ORDER BY c.company_name""")}


def link(db, admin_id, cid, manager_id):
    with db:
        db.execute("BEGIN IMMEDIATE")
        if manager_id not in managers(db, admin_id) and manager_id is not None:
            raise ValueError("Select an active approved company account.")
        if not db.execute("UPDATE demo_companies SET manager_id=? WHERE company_id=?",
                          (manager_id, cid)).rowcount:
            raise ValueError("Unknown demo company.")


def set_password(db, admin_id, cid, password):
    with db:
        db.execute("BEGIN IMMEDIATE")
        auth.require_role(db, admin_id, "admin")
        changed = db.execute("""UPDATE users SET password_hash=?,failed_attempts=0,locked_until=0
            WHERE role='company' AND user_id=(SELECT c.user_id FROM companies c
            JOIN demo_companies d USING(company_id) WHERE c.company_id=?)""",
            (auth.password_hash(password), cid))
        if not changed.rowcount:
            raise ValueError("Unknown demo company.")
        db.execute("UPDATE demo_companies SET password_set=1 WHERE company_id=?", (cid,))


if __name__ == "__main__":
    database.initialize()
    with closing(database.connect()) as db:
        admin = db.execute("SELECT user_id FROM users WHERE role='admin' AND active=1").fetchone()
        if not admin:
            raise SystemExit("Provision an administrator first.")
        provision(db, admin[0])
        for item in choices(db, admin[0]):
            print(item["company_name"], item["pending"], "pending")
        print("Integrity", db.execute("PRAGMA integrity_check").fetchone()[0])
        print("Foreign key errors", len(db.execute("PRAGMA foreign_key_check").fetchall()))
