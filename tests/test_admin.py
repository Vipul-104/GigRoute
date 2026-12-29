import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
import test_partner
from gigroute import admin, auth, company, database, partner


class AdminTests(unittest.TestCase):
    post = test_partner.PartnerPortal.post

    def setUp(self):
        test_partner.PartnerPortal.setUp(self)
        with self.db:
            self.db.execute("""INSERT INTO users(user_id,email,password_hash,role)
                VALUES(4,'admin@example.test','unused','admin')""")
        partner.availability(self.db, 2, True, False)
        self.aid = partner.apply(self.db, 2, self.oid)

    def test_monitoring(self):
        with self.assertRaises(PermissionError):
            admin.pay_errors(self.db,2)
        self.assertTrue(admin.pay_errors(self.db,4).empty)
        estimate = self.db.execute("SELECT take_home FROM pay_forecasts WHERE application_id=?",
                                   (self.aid,)).fetchone()[0]
        company.review(self.db,1,self.aid,"Accepted")
        actual = partner.log_shift(self.db,2,self.aid,12,30,50,60,20,completed=True)
        row = admin.pay_errors(self.db,4).iloc[0]
        self.assertAlmostEqual(row.MAE,abs(estimate-actual))
        self.assertAlmostEqual(row.Bias,estimate-actual)

    def test_permissions(self):
        for uid in (1,2,None):
            for action, args in [(admin.records, ("Partners",)), (admin.overview, ()),
                                 (admin.moderate, (self.oid,)), (admin.set_active, (3,False))]:
                with self.assertRaises(PermissionError):
                    action(self.db,uid,*args)
        with self.assertRaises(ValueError):
            admin.set_active(self.db,4,4,False)
        self.assertFalse({"password_hash","email","latitude","longitude"} &
                         set(admin.records(self.db,4,"Partners").columns))

    def test_suspension(self):
        for uid in (1,2):
            admin.set_active(self.db,4,uid,False)
            self.assertIsNone(auth.account(self.db,uid))
            if uid == 1:
                self.assertNotIn(self.oid, partner.marketplace(self.db,3)[0].opportunity_id.values)
            else:
                with self.assertRaises(ValueError):
                    company.review(self.db,1,self.aid,"Accepted")
            admin.set_active(self.db,4,uid,True)
            self.assertIsNotNone(auth.account(self.db,uid))
        company.review(self.db,1,self.aid,"Accepted")

    def test_moderation(self):
        admin.moderate(self.db,4,self.oid)
        with self.assertRaises(ValueError):
            admin.moderate(self.db,4,self.oid)
        with database.connect(self.path) as db:
            self.addCleanup(db.close)
            self.assertEqual(partner.applications(db,2)[0]["status"],"Rejected")
            self.assertEqual(company.listings(db,1)[0]["status"],"Closed")
            self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())

    def test_dashboard(self):
        connect = database.connect
        with (patch.object(database,"initialize",return_value=None),
              patch.object(database,"connect",side_effect=lambda:connect(self.path))):
            ui = AppTest.from_file(str(database.ROOT/"app.py"),default_timeout=50)
            ui.session_state["user_id"] = 4
            ui.run()
            for section in ["Companies","Partners","Applications","Analytics","Model performance","Opportunities"]:
                ui.radio[0].set_value(section).run()
                self.assertFalse(ui.exception or ui.error)
                if section == "Companies":
                    for label in ["Suspend account","Restore account"]:
                        next(b for b in ui.button if b.label == label).click().run()
                        self.assertFalse(ui.exception or ui.error)
            ui.text_input[0].input(self.oid).run()
            ui.checkbox[0].check().run()
            next(b for b in ui.button if b.label=="Close listing").click().run()
            self.assertFalse(ui.exception or ui.error)
            self.assertEqual(partner.applications(self.db,2)[0]["status"],"Rejected")

