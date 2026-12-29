import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from gigroute import auth, database, verification


class Accounts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo.db"
        database.initialize(self.path)
        self.db = database.connect(self.path)
        self.addCleanup(self.db.close)
        self.secret = secrets.token_urlsafe(20)

    def company(self):
        return auth.register(self.db, "Demo@Example.test", self.secret, "company",
                             "Pune Demo", company_type="Food")

    def test_upgrade_pay_forecasts(self):
        uid = self.company()
        with self.db:
            self.db.execute("DROP TABLE pay_forecasts")
            self.db.execute("PRAGMA user_version=3")
        database.initialize(self.path)
        self.assertEqual(auth.login(self.db, "demo@example.test", self.secret), uid)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM pay_forecasts").fetchone()[0], 0)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 5)

    def test_repeat_and_references(self):
        uid = self.company()
        database.initialize(self.path)
        self.assertEqual(auth.login(self.db, "demo@example.test", self.secret), uid)
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        for table, count in database.COUNTS.items():
            actual = self.db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            self.assertEqual(actual, count + int(table=="companies"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO applications(opportunity_id,partner_id) VALUES('bad','bad')")
        query = "INSERT INTO applications(opportunity_id,partner_id) VALUES('O01826','P0001')"
        self.db.execute(query)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(query)

    def test_consent(self):
        self.db.execute("UPDATE partners SET location_consent=0 WHERE partner_id='P0001'")
        self.assertFalse(self.db.execute("SELECT 1 FROM location_updates WHERE partner_id='P0001'").fetchone())
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("""INSERT INTO location_updates(partner_id,latitude,longitude,is_simulated)
                               VALUES('P0001',18.5,73.8,1)""")

    def test_access(self):
        uid = self.company()
        cid = auth.account(self.db, uid)["company_id"]
        for role in ("partner","admin","company"):
            with self.assertRaises(PermissionError):
                auth.require_role(self.db, uid, role)
        with self.assertRaises(PermissionError):
            auth.review_company(self.db, uid, cid, "Approved")
        admin = auth.bootstrap_admin(self.db, "admin@example.test", self.secret)
        with self.assertRaises(ValueError):
            auth.bootstrap_admin(self.db, "another@example.test", self.secret)
        auth.review_company(self.db, admin, cid, "Approved")
        self.assertEqual(auth.require_role(self.db, uid, "company")["company_id"], cid)
        self.db.execute("UPDATE users SET active=0 WHERE user_id=?", (uid,))
        self.db.commit()
        self.assertIsNone(auth.login(self.db, "demo@example.test", self.secret))
        with self.assertRaises(PermissionError):
            auth.require_role(self.db, uid, "company")

    def test_password_and_registration(self):
        self.company()
        stored = self.db.execute("SELECT password_hash FROM users").fetchone()[0]
        self.assertNotIn(self.secret, stored)
        self.assertNotEqual(stored, auth.password_hash(self.secret))
        self.assertTrue(auth.matches(self.secret, stored))
        with self.assertRaises(ValueError):
            auth.password_hash("short")
        with self.assertRaises(ValueError):
            auth.register(self.db, "DEMO@example.test", self.secret, "company","Example",company_type="Food")
        for role in ("admin","partner"):
            with self.assertRaises(ValueError):
                auth.register(self.db, "new@example.test", self.secret, role, "test")
        self.assertEqual(self.db.execute("SELECT count(*) FROM users").fetchone()[0], 1)
        with patch("gigroute.auth.time.time", return_value=1000):
            for _ in range(5):
                self.assertIsNone(auth.login(self.db, "demo@example.test", "incorrect"))
            self.assertIsNone(auth.login(self.db, "demo@example.test", self.secret))
        with patch("gigroute.auth.time.time", return_value=1301):
            self.assertIsNotNone(auth.login(self.db, "demo@example.test", self.secret))

    def test_upgrade_existing_database(self):
        uid = self.company()
        with self.db:
            self.db.execute("DROP TABLE verification")
            self.db.execute("PRAGMA user_version=1")
        database.initialize(self.path)
        self.assertEqual(auth.account(self.db, uid)["registration_status"], "Pending")
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 5)

    def claims(self, sub):
        return dict(iss="https://accounts.google.com", sub=sub, email=sub+"@gmail.com",
                    exp=4102444800, email_verified=True, is_logged_in=True)

    def test_verification(self):
        import io
        from PIL import Image

        admin = auth.bootstrap_admin(self.db, "admin@example.test", self.secret)
        image = io.BytesIO()
        Image.new("RGB", (10, 10)).save(image, "PNG")
        args = dict(role="partner", name="Example", address="Home", gps=[18, 73],
                    home_area="Kothrud", preferred_shift="Morning", vehicle_type="Scooter",
                    minimum_expected_earnings=500, maximum_travel_distance_km=5,
                    fuel_cost_per_km=1, vehicle_age=2, registration="MH01",
                    licence_number="Example", photo=image.getvalue())
        for changes in (dict(email_verified=False), dict(email="a@example.com"),
                        dict(exp=0), dict(iss="unknown")):
            with self.assertRaises(ValueError):
                verification.identity({**self.claims("test"), **changes})
        with self.assertRaises(ValueError):
            verification.submit(self.db, self.claims("test"), **args)
        args["licence"] = image.getvalue()
        for decision in ("Approved", "Rejected"):
            uid = verification.submit(self.db, self.claims(decision), **args)
            with self.assertRaises(PermissionError):
                auth.require_role(self.db, uid, "partner")
            with self.assertRaises(PermissionError):
                verification.review_partner(self.db, uid, uid, "Approved")
            verification.review_partner(self.db, admin, uid, decision)
            if decision == "Approved":
                auth.require_role(self.db, uid, "partner")
            else:
                with self.assertRaises(PermissionError):
                    auth.require_role(self.db, uid, "partner")

    def test_expired_google_session(self):
        claims = self.claims("returning")
        connect = database.connect
        with (patch.object(database, "initialize", return_value=None),
              patch.object(database, "connect", side_effect=lambda: connect(self.path)),
              patch("streamlit.user") as user, patch("streamlit.login") as login):
            user.get.return_value = True
            user.to_dict.return_value = dict(claims, exp=1)
            ui = AppTest.from_file(str(database.ROOT/"app.py"), default_timeout=30).run()
            self.assertIn("expired", ui.warning[0].value)
            self.assertFalse(ui.radio)
            next(b for b in ui.button if b.label == "Sign in again with Google").click().run()
            login.assert_called_once_with()
            user.to_dict.return_value = dict(claims, email_verified=False)
            ui.run()
            self.assertIn("verified @gmail.com", ui.warning[0].value)
            self.assertFalse(ui.radio)

    def test_streamlit(self):
        auth.bootstrap_admin(self.db, "admin@example.test", self.secret)
        claims = self.claims("shop")
        connect = database.connect
        with (patch.object(database, "initialize", return_value=None),
              patch.object(database, "connect", side_effect=lambda: connect(self.path)),
              patch("streamlit.user") as user):
            user.get.return_value = True
            user.to_dict.return_value = claims
            ui = AppTest.from_file(str(database.ROOT/"app.py"), default_timeout=40).run()
            self.assertFalse(ui.exception)
            ui.radio[0].set_value("Company or local shop").run()
            self.assertIn("GSTIN", [w.label for w in ui.text_input])
            with patch("gigroute.maps.gps") as gps:
                gps.return_value.reading = [18, 73]
                for box, value in zip(ui.text_input, ["Shop", "Pune", "27ABCDE1234F1Z5"], strict=True):
                    box.input(value)
                next(b for b in ui.button if b.label == "Submit for admin review").click().run()
            self.assertFalse(ui.exception or ui.error)
            self.assertEqual(ui.subheader[0].value, "Application received")
            self.assertIn("Pending", ui.info[0].value)
            user.get.return_value = False
            ui.run()
            ui.text_input[0].input("admin@example.test")
            ui.text_input[1].input(self.secret)
            next(b for b in ui.button if b.label == "Sign in").click().run()
            next(b for b in ui.button if b.label == "Approve").click().run()
            self.assertFalse(ui.exception)
            ui.button[0].click().run()
            user.get.return_value = True
            ui.run()
            self.assertEqual(ui.subheader[0].value, "Company account")
