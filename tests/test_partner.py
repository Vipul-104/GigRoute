import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from gigroute import company, database, partner
from gigroute.config import AREA_CENTERS, DEMO_DATE


class PartnerPortal(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"test.db"
        database.initialize(self.path)
        self.db = database.connect(self.path)
        self.addCleanup(self.db.close)
        with self.db:
            for uid,role in [(1,"company"),(2,"partner"),(3,"partner")]:
                self.db.execute("INSERT INTO users(user_id,email,password_hash,role) VALUES(?,?,?,?)",
                                (uid,f"demo{uid}@example.test","unused",role))
            self.db.execute("""INSERT INTO companies(company_id,user_id,company_name,company_type,registration_status)
                               VALUES('DemoID',1,'Example Express','Food','Approved')""")
            for pid, uid in [("TestA",2),("TestB",3)]:
                self.db.execute("""INSERT INTO partners(partner_id,user_id,partner_name,home_area,
                    preferred_working_area,vehicle_type,preferred_shift,minimum_expected_earnings,
                    maximum_travel_distance_km,fuel_cost_per_km)
                    VALUES(?,?,?,'Kothrud','Kothrud','Scooter','Morning',500,10,2)""",(pid,uid,pid))
                self.db.execute("INSERT INTO partner_availability(partner_id) VALUES(?)",(pid,))
        self.site = company.save_site(self.db,1,"Demo pickup","Kothrud",*AREA_CENTERS["Kothrud"],5.)
        self.oid = self.post()

    def post(self):
        return company.publish(self.db,1,self.site,DEMO_DATE,"Morning",6,35,100,3.,50,10,3,1,3.)

    def test_location_and_identity(self):
        with self.assertRaises(PermissionError):
            partner.profile(self.db,1)
        with self.assertRaises(ValueError):
            partner.availability(self.db,2,True,False,AREA_CENTERS["Kothrud"])
        partner.availability(self.db,2,True,True,AREA_CENTERS["Kothrud"])
        p = partner.profile(self.db,2)
        self.assertIs(p["available_now"],True)
        self.assertEqual(p["latitude"],AREA_CENTERS["Kothrud"][0])
        partner.availability(self.db,2,True,False)
        self.assertIsNone(partner.profile(self.db,2)["latitude"])
        self.assertFalse(partner.profile(self.db,3)["available_now"])
        with self.assertRaises(ValueError):
            partner.update_profile(self.db,2,"test","Kothrud","Baner","Evening","Bicycle",1,300,8,2)

    def test_sqlite_catalog_and_preferences(self):
        offers, ranked = partner.marketplace(self.db,2)
        self.assertTrue(ranked.empty)
        self.assertIn(self.oid, offers.opportunity_id.values)
        partner.availability(self.db,2,True,False)
        offers, ranked = partner.marketplace(self.db,2)
        self.assertGreater(offers.company_id.nunique(),1)
        demo = ranked.set_index("opportunity_id").loc[self.oid]
        self.assertEqual(offers.loc[offers.linked_account,"opportunity_id"].tolist(),[self.oid])
        self.assertEqual(demo.time_score,100)
        self.assertAlmostEqual(demo.estimated_take_home, demo.predicted_net+100)
        print("Test catalog:",len(offers),"eligible:",len(ranked),"demo take-home:",demo.estimated_take_home)
        partner.update_profile(self.db,2,"Test","Kothrud","Baner","Evening","Scooter",12,500,10,2)
        updated = partner.marketplace(self.db,2)[1].set_index("opportunity_id").loc[self.oid]
        self.assertAlmostEqual(demo.score-updated.score,27.5)
        company.close_listing(self.db,1,self.oid)
        with self.assertRaises(ValueError):
            partner.apply(self.db,2,self.oid)

    def test_application_boundaries(self):
        with self.assertRaises(ValueError):
            partner.apply(self.db,2,self.oid)
        partner.availability(self.db,2,True,False)
        aid = partner.apply(self.db,2,self.oid)
        self.assertEqual(company.listings(self.db,1)[0]["available_vacancies"],1)
        self.assertEqual(partner.applications(self.db,3),[])
        with self.assertRaises(ValueError):
            partner.apply(self.db,2,self.oid)
        with self.assertRaises(ValueError):
            partner.withdraw(self.db,3,aid)
        partner.withdraw(self.db,2,aid)
        self.assertEqual(company.applications(self.db,1)[0]["status"],"Withdrawn")
        with self.assertRaises(ValueError):
            partner.apply(self.db,2,self.oid)
        oid = self.post()
        company.review(self.db,1,partner.apply(self.db,2,oid),"Accepted")
        with self.assertRaises(ValueError):
            partner.apply(self.db,2,self.post())

    def test_earnings(self):
        partner.availability(self.db,2,True,False)
        aid = partner.apply(self.db,2,self.oid)
        def log(uid=2,done=True):
            return partner.log_shift(self.db,uid,aid,3,20.,0.,80.,140.,completed=done)
        with self.assertRaises(ValueError):
            log()
        company.review(self.db,1,aid,"Accepted")
        with self.assertRaises(ValueError):
            log(3)
        with self.assertRaises(ValueError):
            log(done=False)
        self.assertEqual(log(),-15)
        with self.assertRaises(ValueError):
            log()
        self.assertTrue(partner.earnings(self.db,3).empty)
        self.assertEqual(partner.earnings(self.db,2).net_earnings.tolist(),[-115])

    def test_two_portals(self):
        connect = database.connect
        def session(uid):
            ui = AppTest.from_file(str(database.ROOT/"app.py"),default_timeout=50)
            ui.session_state["user_id"]=uid
            return ui.run()
        def visit(ui,section):
            ui.radio[0].set_value(section).run()
            self.assertFalse(ui.exception or ui.error)
        def click(ui,label):
            next(b for b in ui.button if b.label==label).click().run()
            self.assertFalse(ui.exception or ui.error)
        with (patch.object(database,"initialize",return_value=None),
              patch.object(database,"connect",side_effect=lambda:connect(self.path))):
            p = session(2)
            visit(p,"Profile")
            p.text_input[0].input("My test profile")
            click(p,"Save profile")
            visit(p,"Availability")
            p.toggle[0].set_value(True)
            click(p,"Save availability")
            visit(p,"Overview")
            self.assertTrue(any("Top marketplace match" in m.value for m in p.markdown))
            visit(p,"Daily plan")
            self.assertTrue(any(b.label=="Apply for shift" for b in p.button))
            from gigroute.roads import Leg
            with patch("gigroute.roads.matrix", side_effect=lambda points:
                       {(a,b): Leg(2,10) for a in points for b in points}):
                click(p,"Compare road routes")
                self.assertTrue(any(m.label=="Effective ₹/hour" for m in p.metric))
                click(p,"Use shift-only plan")
            visit(p,"Marketplace")
            self.assertEqual(len(p.multiselect[0].value),2)
            self.assertEqual(len(p.get("plotly_chart")), 1)
            p.checkbox[0].check().run()
            self.assertEqual(p.multiselect[0].value,[self.oid])
            p.selectbox[0].select("Example Express").run()
            click(p,"Apply for this shift")
            visit(p,"Applications")
            self.assertEqual(partner.applications(self.db,2)[0]["status"],"Pending")
            employer = session(1)
            visit(employer,"Applications")
            click(employer,"Accept application")
            click(p,"Refresh decisions")
            self.assertTrue(any("accepted your application" in s.value for s in p.success))
            click(p,"Start delivery")
            self.assertTrue(any("Delivery in progress" in s.value for s in p.info))
            visit(p,"Daily plan")
            self.assertTrue(any("Accepted" in m.value for m in p.markdown))
            visit(p,"Earnings")
            self.assertEqual(len(p.get("plotly_chart")), 1)
            self.assertIn("Expected", p.get("plotly_chart")[0].proto.spec)
            for box in p.number_input:
                box.set_value({"Completed deliveries":12,"Delivery distance (km)":30.,
                    "Incentive earned (₹)":50.,"Reported fuel or charging expense (₹)":60.,
                    "Other expenses (₹)":20.}[box.label])
            p.checkbox[0].check()
            click(p,"Record earnings")
            self.assertEqual(partner.earnings(self.db,2).total_net_earnings.tolist(),[490.])
            self.assertEqual(len(p.get("plotly_chart")),1)
            self.assertIn("Reported", p.get("plotly_chart")[0].proto.spec)
            self.assertNotIn("Expected", p.get("plotly_chart")[0].proto.spec)
            visit(p,"Overview")
            self.assertEqual(p.metric[-1].value,"₹490.00")
            self.assertTrue(any("Average per reported day" in m.value for m in p.markdown))
