import unittest
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd

from gigroute.earnings_prediction import MODEL
from gigroute.recommendation import DATA, WEIGHTS, catalog, load_data, recommend, score


class RecommendationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        partners, cls.listings = load_data()
        cls.p = partners.loc["P0001"].to_dict()
        cls.model = joblib.load(MODEL)

    def rank(self, **changes):
        return recommend(self.p | changes, self.listings, model=self.model)

    def test_catalog(self):
        o, w, c = [pd.read_csv(DATA / f"{name}.csv") for name in
                   ("opportunities", "warehouses", "companies")]
        self.assertEqual(len(self.listings), 160)
        self.assertTrue(catalog(o, w, c.assign(registration_status="Pending")).empty)
        self.assertTrue(catalog(o.assign(available_vacancies=0), w, c).empty)
        self.assertTrue(catalog(o, w, c, "2027-01-11").empty)
        for state in ("Closed", "Filled"):
            self.assertTrue(catalog(o.assign(status=state), w, c).empty)
        self.assertTrue(catalog(o.assign(company_id="missing"), w, c).empty)

    def test_privacy(self):
        a = self.rank(location_consent=False, latitude=18.61, longitude=73.9)
        b = self.rank(location_consent="False", latitude=18.48, longitude=73.8)
        pd.testing.assert_frame_equal(a, b)
        self.assertTrue(a.distance_source.eq("Area center (Kothrud)").all())
        self.assertFalse({"latitude","longitude","partner_id"} & set(a.columns))
        manual = recommend(self.p, self.listings, manual_area="Wakad", model=self.model)
        self.assertTrue(manual.distance_source.eq("Area center (Wakad)").all())
        self.assertFalse(manual.empty)

    def test_empty_without_prediction(self):
        with patch("gigroute.recommendation.estimate") as predict:
            self.assertTrue(self.rank(available_now=False).empty)
            self.assertTrue(self.rank(maximum_travel_distance_km=.01).empty)
            self.assertTrue(recommend(self.p, self.listings.iloc[:0]).empty)
            predict.assert_not_called()

    def test_preferences(self):
        base = self.rank().set_index("opportunity_id")
        evening = self.rank(preferred_shift="Evening").set_index("opportunity_id")
        self.assertNotEqual(base.index[0], evening.index[0])
        self.assertEqual(evening.iloc[0]["shift"], "Evening")
        higher = self.rank(minimum_expected_earnings=900).set_index("opportunity_id").loc[base.index]
        self.assertTrue((higher.earnings_score <= base.earnings_score).all())
        self.assertLess(higher.meets_minimum.sum(), base.meets_minimum.sum())
        other = self.rank(preferred_working_area="Karve Nagar").set_index("opportunity_id").loc[base.index]
        delta = (other.location_score - base.location_score)[base.area.eq("Karve Nagar")]
        self.assertGreater(len(delta), 0)
        np.testing.assert_allclose(delta, 30)
        close = self.rank(maximum_travel_distance_km=3)
        self.assertSetEqual(set(close.opportunity_id),set(base.index[base.distance_km<=3]))

    def test_components(self):
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1)
        example = pd.DataFrame(dict(estimated_take_home=[-1,507,1000], distance_km=[10.,5.,0.],
            incentive_amount=[0,200,500], area=["Baner","Kothrud","Kothrud"],
            shift=["Morning","Afternoon","Afternoon"]))
        scored = score(self.p, example)
        np.testing.assert_allclose(scored.score, [0, 75.75, 100])
        for change in ({"maximum_travel_distance_km":0}, {"minimum_expected_earnings":0}):
            with self.assertRaises(ValueError):
                self.rank(**change)

    def test_ties(self):
        first = self.listings.loc[self.listings.opportunity_id=="O01826"]
        both = pd.concat([first.assign(opportunity_id="B"), first.assign(opportunity_id="A")],
                         ignore_index=True)
        ranked = recommend(self.p, both, model=self.model)
        self.assertEqual(list(ranked.opportunity_id), ["A","B"])
        pd.testing.assert_frame_equal(ranked, recommend(self.p, both.iloc[::-1], model=self.model))


if __name__ == "__main__":
    unittest.main()
