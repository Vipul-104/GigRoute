import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from gigroute import company as api, database
from gigroute.config import AREA_CENTERS, DEMO_DATE
from gigroute.workforce_prediction import DATA, forecast
import pandas as pd


class CompanyPortal(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "demo.db"
        database.initialize(self.path)
        self.db = database.connect(self.path)
        self.addCleanup(self.db.close)
        with self.db:
            for uid in (1, 2):
                self.db.execute("INSERT INTO users(user_id,email,password_hash,role) VALUES(?,?,?,'company')",
                                (uid,f"company{uid}@example.test","unused"))
                self.db.execute("""INSERT INTO companies(company_id,user_id,company_name,company_type,registration_status)
                    VALUES(?,?,?,'Food','Approved')""",(f"Test{uid}",uid,f"Company {uid}"))

    def site(self, name="Hub"):
        return api.save_site(self.db,1,name,"Kothrud",*AREA_CENTERS["Kothrud"],5.)

    def offer(self, site, vacancies=2, oid=None):
        return api.publish(self.db,1,site,DEMO_DATE,"Morning",6,30,0,3,100,10,20,vacancies,3,oid)

    def apply(self, oid, partner="P0001"):
        with self.db:
            return self.db.execute("INSERT INTO applications(opportunity_id,partner_id) VALUES(?,?)",
                                   (oid,partner)).lastrowid

    def test_isolation(self):
        wid = self.site()
        oid = self.offer(wid)
        aid = self.apply(oid)
        self.assertFalse(api.sites(self.db,2) or api.listings(self.db,2) or api.applications(self.db,2))
        with self.assertRaises(PermissionError):
            api.nearby(self.db,2,wid,10)
        with self.assertRaises(ValueError):
            api.review(self.db,2,aid,"Accepted")
        with self.assertRaises(ValueError):
            api.close_listing(self.db,2,oid)
        with self.db:
            self.db.execute("UPDATE companies SET registration_status='Suspended' WHERE user_id=1")
        with self.assertRaises(PermissionError):
            self.site()

    def test_terms_and_capacity(self):
        wid = self.site()
        with self.assertRaises(ValueError):
            self.offer(wid,21)
        with self.assertRaises(ValueError):
            api.save_site(self.db,1,"site","Baner",73.,18.,3)
        oid = self.offer(wid)
        self.offer(wid,1,oid)
        a = self.apply(oid)
        self.apply(oid,"P0002")
        with self.assertRaises(ValueError):
            self.offer(wid,2,oid)
        api.review(self.db,1,a,"Accepted")
        with self.assertRaises(ValueError):
            api.review(self.db,1,a,"Accepted")
        listing = api.listings(self.db,1)[0]
        self.assertEqual((listing["status"], listing["available_vacancies"]),("Filled",0))
        self.assertEqual({r["status"] for r in api.applications(self.db,1)},{"Accepted","Rejected"})

    def test_overlapping_and_closure(self):
        first, second = self.offer(self.site()), self.offer(self.site("Other"))
        a, b = self.apply(first), self.apply(second)
        api.review(self.db,1,a,"Accepted")
        with self.assertRaises(ValueError):
            api.review(self.db,1,b,"Accepted")
        self.assertEqual(sum(r["available_vacancies"] for r in api.listings(self.db,1)),3)
        api.review(self.db,1,b,"Rejected")
        self.apply(first,"P0002")
        api.close_listing(self.db,1,first)
        self.assertCountEqual([a["status"] for a in api.applications(self.db,1)],["Rejected","Rejected","Accepted"])

    def test_workforce(self):
        wid = self.site()
        self.offer(wid)
        self.offer(self.site("Second"))
        api.save_site(self.db,1,"Updated","Kothrud",*AREA_CENTERS["Kothrud"],7.,wid)
        totals = api.nearby(self.db,1,wid,7)
        print("Kothrud demo",totals)
        self.assertGreater(totals["total"],0)
        self.assertEqual(totals["total"],sum(totals["by_shift"].values()))
        self.assertLessEqual(api.nearby(self.db,1,wid,3,"Morning",True)["total"],totals["by_shift"]["Morning"])
        grid = forecast(pd.read_csv(DATA / "workforce_history.csv"),DEMO_DATE,14)
        plan = api.area_plan(self.db,1,"Kothrud",DEMO_DATE,grid)
        print(plan)
        self.assertEqual(plan.required.sum(),40)
        self.assertEqual(plan.loc["Morning","gap"],40-plan.loc["Morning","predicted_available"])
        self.assertEqual(api.area_plan(self.db,2,"Kothrud",DEMO_DATE,grid).required.sum(),0)

    def test_ui(self):
        connect = database.connect
        with (patch.object(database,"initialize",return_value=None),
              patch.object(database,"connect",side_effect=lambda:connect(self.path))):
            ui = AppTest.from_file(str(database.ROOT/"app.py"), default_timeout=40)
            ui.session_state["user_id"]=1
            ui.run()
            def section(name):
                ui.radio[0].set_value(name).run()
                self.assertFalse(ui.exception or ui.error)
            def click(label):
                next(b for b in ui.button if b.label==label).click().run()
                self.assertFalse(ui.exception or ui.error)
            section("Profile")
            ui.text_input[0].input("New name")
            click("Save profile")
            self.assertEqual(api.profile(self.db,1)["company_name"],"New name")
            section("Warehouses")
            ui.text_input[0].input("Central")
            click("Save warehouse")
            section("Workforce")
            section("Opportunities")
            click("Publish shift")
            ui.radio[1].set_value("Edit").run()
            click("Save changes")
            self.apply(api.listings(self.db,1)[0]["opportunity_id"])
            section("Applications")
            click("Accept application")
            section("Overview")
            self.assertEqual(ui.metric[2].value,"5")
            self.assertTrue(any("Weekly staffing outlook" in m.value for m in ui.markdown))
            ui.selectbox(key="outlook_shift").select("Evening").run()
            self.assertFalse(ui.exception or ui.error)
            section("Opportunities")
            ui.radio[1].set_value("Deactivate").run()
            ui.checkbox[0].check().run()
            click("Close listing")
            self.assertEqual(api.listings(self.db,1)[0]["status"],"Closed")
