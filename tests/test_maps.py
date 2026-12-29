import unittest
from unittest.mock import patch

import requests
from streamlit.testing.v1 import AppTest
from gigroute import database, partner, maps
import test_partner


class MapTests(unittest.TestCase):
    setUp = test_partner.PartnerPortal.setUp
    post = test_partner.PartnerPortal.post

    def test_preview(self):
        profile = partner.profile(self.db, 2)
        self.assertIsNone(maps.preview(profile, [18.5, 73.8]))
        profile["location_consent"] = True
        self.assertIsNone(maps.preview(profile, [0, 0]))
        self.assertEqual(maps.preview(profile, [18.5, 73.8])["latitude"], 18.5)
        self.assertIsNone(profile["latitude"])

    @patch("gigroute.maps.requests.get")
    def test_route(self, get):
        args = ((18.5, 73.8), (18.51, 73.81))
        payload = {"code":"Ok", "routes":[{"distance":2300, "duration":360,
                   "geometry":{"coordinates":[[73.8,18.5],[73.81,18.51]]}}]}
        get.return_value.json.return_value = payload
        self.assertEqual(maps.route(*args), (2.3, 6, list(args)))
        self.assertIn("73.800000,18.500000", get.call_args.args[0])
        for bad in [{}, {"code":"NoRoute"}, {"code":"Ok","routes":[]}]:
            get.return_value.json.return_value = bad
            self.assertIsNone(maps.route(*args))
        get.side_effect = requests.Timeout
        self.assertIsNone(maps.route(*args))

    def test_dashboards(self):
        partner.availability(self.db, 2, True, True)
        connect = database.connect
        with (patch.object(database,"initialize",return_value=None),
              patch.object(database,"connect",side_effect=lambda:connect(self.path)),
              patch.object(maps,"route",return_value=None) as route):
            for uid, tab in [(1,"Supply map"), (2,"Trip map")]:
                ui = AppTest.from_file(str(database.ROOT/"app.py"),default_timeout=50)
                ui.session_state["user_id"] = uid
                ui.run()
                ui.radio[0].set_value(tab).run()
                self.assertFalse(ui.exception or ui.error)
                self.assertTrue(ui.selectbox)
                if uid == 1:
                    self.assertEqual(ui.metric[2].value, "3")
                    self.db.execute("UPDATE opportunities SET required_partners=70 WHERE opportunity_id=?", (self.oid,))
                    self.db.commit()
                    ui.radio[1].set_value("Low supply").run()
                    self.assertFalse(ui.exception or ui.error)
                    self.assertTrue(any("Largest visible gap" in w.value for w in ui.warning))
                    self.assertIn("heatmap", ui.get("plotly_chart")[0].proto.spec)
                    ui.toggle[0].set_value(True).run()
                    self.assertFalse(ui.exception or ui.error)
                else:
                    self.assertEqual(ui.metric[0].label, "Estimated take-home")
            ui.radio[1].set_value("Browser GPS").run()
            self.assertFalse(ui.exception or ui.error)
            route.assert_not_called()
            next(b for b in ui.button if b.label.startswith("Share both")).click().run()
            route.assert_called_once()
            self.assertTrue(ui.warning)
            selected = next(w for w in ui.selectbox if w.label=="Recommended shift").value
            next(b for b in ui.button if b.label=="Review in Marketplace").click().run()
            self.assertFalse(ui.exception or ui.error)
            self.assertEqual(ui.radio[0].value, "Marketplace")
            self.assertEqual(next(w for w in ui.selectbox if w.label=="Opportunity to review").value, selected)

