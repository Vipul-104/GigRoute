"""Exercise the same local services as the Next.js export against an isolated database."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from gigroute import database, web
import test_partner


class WebTests(unittest.TestCase):
    post = test_partner.PartnerPortal.post

    def setUp(self):
        test_partner.PartnerPortal.setUp(self)
        connect = database.connect
        self.enterContext(patch.object(database,"initialize", return_value=None))
        self.enterContext(patch.object(database,"connect",side_effect=lambda:connect(self.path)))
        self.client = self.enterContext(TestClient(web.app, headers={"X-GigRoute":"web"}))

    def login(self, uid):
        with patch.object(web.auth,"login",return_value=uid):
            result = self.client.post("/api/login",json={"email":"test@example.com","password":"test"})
            self.assertEqual(result.status_code,200)

    def test_workspace(self):
        c = self.client
        self.assertEqual(c.get("/api/workspace").status_code,401)
        self.assertEqual(c.post("/api/action",json={"action":"apply","oid":self.oid}).status_code,401)
        self.assertEqual(c.post("/api/logout",headers={"origin":"https://example.com"}).status_code,403)
        self.login(2)
        self.assertEqual(c.get("/api/workspace").json()["role"],"partner")
        self.assertTrue(c.post("/api/action",json={"action":"available","available":True}).is_success)
        self.assertTrue(c.post("/api/action",json={"action":"apply","oid":self.oid}).is_success)
        aid = c.get("/api/workspace").json()["apps"][0]["application_id"]
        start = {"action":"start","aid":aid}
        self.assertEqual(c.post("/api/action",json=start).status_code,400)
        body = {"action":"accept","aid":aid}
        self.assertEqual(c.post("/api/action",json=body).status_code,403)
        self.login(1)
        self.assertEqual(c.get("/api/workspace").json()["role"],"company")
        self.assertTrue(c.post("/api/action",json=body).is_success)
        self.login(3)
        self.assertEqual(c.get("/api/deliveries").json(),[])
        self.assertEqual(c.post("/api/action",json=start).status_code,400)
        self.login(2)
        self.assertEqual(c.get("/api/deliveries").json(),[[aid,"Accepted",None,None]])
        self.assertTrue(c.post("/api/action",json=start).is_success)
        self.assertTrue(c.get("/api/deliveries").json()[0][2])
        self.assertEqual(c.post("/api/action",json=start).status_code,400)
        plan = c.post("/api/plan",json=dict(day=str(web.DEMO_DATE),hours=12,target=800,start=6,end=24,gap=30))
        self.assertTrue(any(s["oid"]==self.oid and s["status"]=="Accepted" for s in plan.json()["shifts"]))
        self.assertTrue(c.post("/api/action",json={"action":"record","aid":aid,"completed":True}).is_success)
        self.assertTrue(c.get("/api/deliveries").json()[0][3])
        c.post("/api/logout")
        self.assertEqual(c.get("/api/workspace").status_code,401)

    def test_previews_and_admin(self):
        for role in ["partner","company"]:
            result = self.client.get("/api/workspace?demo="+role).json()
            self.assertTrue(result["demo"])
            self.assertEqual(len(result["forecast"]),210)
            self.assertTrue(result["offers"])
        with self.db:
            self.db.execute("INSERT INTO users(user_id,email,password_hash,role) VALUES(4,'admin@example.com','unused','admin')")
        self.login(4)
        self.assertIn("reports",self.client.get("/api/workspace").json())

    def test_registration_and_review(self):
        import io, time
        from PIL import Image
        from unittest.mock import AsyncMock
        c = self.client
        with self.db:
            self.db.execute("INSERT INTO users(user_id,email,password_hash,role) VALUES(4,'review@example.com','unused','admin')")
        claims = dict(iss="https://accounts.google.com",sub="fake-google-id",email_verified=True,
                      exp=int(time.time())+600,email="web.test@gmail.com")
        response = AsyncMock(return_value={"userinfo":claims})
        with patch("authlib.integrations.starlette_client.apps.StarletteOAuth2App.authorize_access_token",response):
            self.assertEqual(c.get("/oauth2callback",follow_redirects=False).status_code,303)
            self.assertEqual(c.get("/api/workspace").json()["role"],"registration")
            image=io.BytesIO()
            Image.new("RGB",(2,2)).save(image,"PNG")
            form=dict(role="partner",vehicle_type="Bicycle",home_area="Kothrud",preferred_working_area="Kothrud",
                      preferred_shift="Morning",minimum_expected_earnings=500,maximum_travel_distance_km=10,
                      fuel_cost_per_km=0,vehicle_age=2,lat=18.5,lon=73.8,name="Web test",address="Test")
            r=c.post("/api/register",data=form,files={"photo":("a.png",image.getvalue(),"image/png")})
            self.assertTrue(r.is_success,r.text)
            self.assertEqual(c.get("/api/workspace").json()["status"],"Pending")
            self.login(4)
            item=c.get("/api/workspace").json()["pending"][0]
            uid=item["user_id"]
            url=f"/api/evidence/{uid}/photo"
            self.assertEqual(c.get(url).content,image.getvalue())
            self.login(2)
            self.assertEqual(c.get(url).status_code,403)
            self.login(4)
            self.assertTrue(c.post("/api/action",json=dict(action="review",target=uid,decision="Approved")).is_success)
            self.assertEqual(c.get(url).status_code,404)
            c.post("/api/logout")
            c.get("/oauth2callback",follow_redirects=False)
            self.assertEqual(c.get("/api/workspace").json()["name"],"Web test")

    def test_workspace_tools(self):
        c=self.client
        self.login(2)
        def act(action,**fields):
            response=c.post("/api/action",json=dict(action=action,**fields))
            self.assertTrue(response.is_success,response.text)
        act("profile",name="Driver",home="Kothrud",area="Baner",shift="Morning",vehicle="Scooter",
            months=14,minimum=400,limit=15,rate=2)
        act("location",consent=True,lat=18.5,lon=73.8)
        self.assertEqual(c.get("/api/workspace").json()["source"],"Shared location")
        act("location",consent=False)
        self.assertIsNone(c.get("/api/workspace").json()["profile"]["latitude"])
        self.login(1)
        act("business",name="Demo Express",category="Courier")
        act("site",wid=self.site,site="New name",area="Kothrud",lat=18.5,lon=73.8,radius=4)
        act("publish",oid=self.oid,site=self.site,pay=22,orders=3,distance=4)
        self.assertEqual(c.get("/api/workspace").json()["offers"][0]["payment_per_delivery"],22)
        self.assertIn("total",c.get("/api/nearby",params=dict(wid=self.site,radius=5)).json())
        self.assertEqual(c.get("/api/workspace?managed=C001").status_code,403)
        with self.db:
            self.db.execute("INSERT INTO users(user_id,email,password_hash,role) VALUES(4,'demo-admin@example.com','unused','admin')")
        self.login(4)
        act("provision")
        act("link",target=1,cid="C001")
        self.login(1)
        self.assertEqual(c.get("/api/workspace?managed=C001").json()["profile"]["company_id"],"C001")
        self.assertEqual(c.post("/api/action",json=dict(action="close",oid=self.oid,managed="C001")).status_code,400)
        with patch("gigroute.roads.route",return_value=(2,6,[(18.5,73.8),(18.51,73.81)])):
            result=c.post("/api/route",json=dict(start=[18.5,73.8],end=[18.51,73.81]))
            self.assertEqual(result.json()["minutes"],6)

    def test_market_staffing(self):
        self.login(1)
        def counts():
            grid = self.client.get("/api/workspace").json()["supplyGrid"]
            row = next(r for r in grid if r["area"]=="Kothrud" and r["shift"]=="Morning"
                       and r["date"]==str(web.DEMO_DATE))
            return row["own"], row["others"], row["ownOpen"], row["available_vacancies"]
        self.assertEqual(counts(), (3,0,1,1))
        with self.db:
            self.db.execute("UPDATE opportunities SET status='Filled',available_vacancies=0 WHERE opportunity_id=?", (self.oid,))
        self.assertEqual(counts(),(3,0,0,0))
        with self.db:
            self.db.execute("UPDATE opportunities SET status='Closed' WHERE opportunity_id=?", (self.oid,))
        self.assertEqual(counts(),(0,0,0,0))
        grid = web.market_grid(self.db,"C002",True)
        jan = {r["date"]:r for r in grid if r["area"]=="Kothrud" and r["shift"]=="Morning"}
        self.assertEqual(jan["2027-01-01"]["others"],22)
        self.assertEqual(jan["2027-01-01"]["available_vacancies"],12)
        self.assertEqual(jan["2027-01-02"]["others"],11)
        self.assertEqual(jan["2027-01-08"]["others"],17)

    def test_shift_counts(self):
        from gigroute import company,partner
        def tally():
            return company.staffing_counts(self.db,company.sites(self.db,1),company.listings(self.db,1))[0]
        before=tally()
        self.assertEqual(before["required"],1)
        partner.availability(self.db,2,True,False)
        available=tally()["available"]
        self.assertEqual(available,before["available"]+1)
        aid=partner.apply(self.db,2,self.oid)
        self.assertEqual(tally()["required"],1)
        company.review(self.db,1,aid,"Accepted")
        self.assertEqual(tally()["available"],available-1)
        self.assertEqual(tally()["required"],0)
        data=self.client.get("/api/workspace?demo=company").json()
        jan=next(r for r in data["staffing"] if r["site"]=="W001" and r["date"]=="2027-01-01" and r["shift"]=="Morning")
        self.assertEqual(jan["required"],12)
