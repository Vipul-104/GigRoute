"""SQLite setup. Run python -m gigroute.database once or start the Streamlit app."""
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/gigroute.sqlite3"
SCHEMA = ROOT / "database/schema.sql"
DATA = ROOT / "data/processed"
COUNTS = {"companies": 8, "warehouses": 20, "partners": 500, "partner_availability": 500,
          "opportunities": 2000, "earnings_logs": 10000, "location_updates": 343}


def connect(path=DB):
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def records(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if row["is_simulated"] != "True":
                raise ValueError("Expected simulated data")
            for key in ("is_simulated", "location_consent", "available_now"):
                if key in row:
                    row[key] = {"True": 1, "False": 0}[row[key]]
            yield row


def seed(db):
    # SQL identifiers come from the local schema and fixed table list only.
    def insert(table, rows, omit=()):
        columns = [r["name"] for r in db.execute(f"PRAGMA table_info({table})")
                   if r["name"] not in omit]
        values = (tuple(row[k] for k in columns) for row in rows)
        db.executemany(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})", values)

    insert("companies", records("companies"), ["user_id"])
    insert("warehouses", records("warehouses"))
    partners = list(records("delivery_partners"))
    insert("partners", partners, ["user_id"])
    insert("partner_availability", partners, ["updated_at"])
    insert("location_updates", (p for p in partners if p["location_consent"]),
           ["location_id", "recorded_at"])
    insert("opportunities", records("opportunities"))
    insert("earnings_logs", (dict(row, source="simulated_history")
                             for row in records("historical_earnings")))
    for table, count in COUNTS.items():
        if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != count:
            raise ValueError(f"Unexpected initial count for {table}")


def initialize(path=DB):
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 5:
            return
        if version == 4:
            add_delivery_starts(db)
            return
        if version == 3:
            add_pay_forecasts(db)
            return
        if version not in (0, 1, 2):
            raise RuntimeError("Unsupported database version.")
        verification = SCHEMA.with_name("verification.sql").read_text(encoding="utf8")
        if version in (1, 2):
            if version == 1:
                db.execute(verification)
            add_demo_access(db)
            add_pay_forecasts(db)
            return
        if version or db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
            raise RuntimeError("Unexpected existing database. No import performed.")
        # executescript implicitly commits in Python 3.11. Execute complete statements
        # individually to keep the schema and seed records in the same transaction.
        statement = ""
        for line in SCHEMA.read_text(encoding="utf8").splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                db.execute(statement)
                statement = ""
        if statement.strip():
            raise ValueError("Incomplete schema")
        seed(db)
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Broken reference")
        db.execute(verification)
        add_demo_access(db)
        add_pay_forecasts(db)


def add_pay_forecasts(db):
    db.execute("""CREATE TABLE IF NOT EXISTS pay_forecasts (
        application_id INTEGER PRIMARY KEY REFERENCES applications(application_id),
        take_home REAL NOT NULL, model_name TEXT NOT NULL
    )""")
    add_delivery_starts(db)


def add_delivery_starts(db):
    db.execute("""CREATE TABLE IF NOT EXISTS delivery_starts (
        application_id INTEGER PRIMARY KEY REFERENCES applications(application_id),
        started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("PRAGMA user_version=5")


def add_demo_access(db):
    db.execute("""CREATE TABLE IF NOT EXISTS demo_companies (
        company_id TEXT PRIMARY KEY NOT NULL REFERENCES companies(company_id),
        manager_id INTEGER REFERENCES users(user_id),
        password_set INTEGER NOT NULL DEFAULT 0 CHECK(password_set IN (0,1))
    )""")
    db.execute("PRAGMA user_version=3")


if __name__ == "__main__":
    initialize()
    with closing(connect()) as db:
        for table in ("users", *COUNTS, "applications"):
            print(table, db.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
        print("Integrity", db.execute("PRAGMA integrity_check").fetchone()[0])
