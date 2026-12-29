import secrets
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest

import test_admin
from gigroute import admin, auth, company, database, demo_companies as demo, partner


class DemoAccounts(unittest.TestCase):
    setUp = test_admin.AdminTests.setUp
    post = test_admin.AdminTests.post

    def rapidmart(self):
        demo.provision(self.db, 4)
        rows = demo.choices(self.db, 4)
        self.assertEqual(len(rows), 8)
        return next(r for r in rows if r["company_name"] == "RapidMart")

    def test_scopes(self):
        row = self.rapidmart()
        cid = row["company_id"]
        self.assertEqual(self.rapidmart()["email"], row["email"])
        password = secrets.token_urlsafe(20)
        demo.set_password(self.db, 4, cid, password)
        account = auth.login(self.db, row["email"], password)
        self.assertEqual(company.owner(self.db, account), cid)
        with self.assertRaises(PermissionError):
            demo.set_password(self.db, 1, cid, password)
        with self.assertRaises(PermissionError):
            demo.link(self.db, 2, cid, None)
        for invalid in (2, 4, account):
            with self.assertRaises(ValueError):
                demo.link(self.db, 4, cid, invalid)
        other = demo.Workspace(1, cid)
        with self.assertRaises(PermissionError):
            company.sites(self.db, other)
        demo.link(self.db, 4, cid, 1)
        self.assertEqual(company.owner(self.db, 1), "DemoID")
        self.assertEqual(company.owner(self.db, other), cid)
        with self.assertRaises(ValueError):
            company.review(self.db, other, self.aid, "Accepted")
        admin.set_active(self.db, 4, 1, False)
        with self.assertRaises(PermissionError):
            company.sites(self.db, other)
        admin.set_active(self.db, 4, 1, True)
        demo.link(self.db, 4, cid, None)
        with self.assertRaises(PermissionError):
            company.sites(self.db, other)

    def test_admin_review(self):
        row = self.rapidmart()
        _, offers = partner.marketplace(self.db, 2)
        oid = offers.loc[offers.company_id == row["company_id"], "opportunity_id"].iloc[0]
        aid = partner.apply(self.db, 2, oid)
        connect = database.connect
        with (patch.object(database, "initialize", return_value=None),
              patch.object(database, "connect", side_effect=lambda: connect(self.path))):
            ui = AppTest.from_file(str(database.ROOT/"app.py"), default_timeout=40)
            ui.session_state["user_id"] = 4
            ui.run()
            ui.radio[0].set_value("Demo companies").run()
            self.assertFalse(ui.exception or ui.error)
            next(b for b in ui.button if b.label == "Accept application").click().run()
            self.assertFalse(ui.exception or ui.error)
            self.assertEqual(self.db.execute("SELECT status FROM applications WHERE application_id=?",
                                             (aid,)).fetchone()[0], "Accepted")

