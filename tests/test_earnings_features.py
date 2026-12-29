import unittest
import pandas as pd

from gigroute.earnings_features import DATA, FEATURES, build, prediction_inputs


class EarningsFeaturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e, cls.o, cls.p = (pd.read_csv(DATA / f"{name}.csv") for name in
                              ["historical_earnings", "opportunities", "delivery_partners"])

    def test_alignment(self):
        x, y, keys = build(self.e.iloc[::-1], self.o, self.p)
        self.assertEqual(x.shape, (10000, 9))
        self.assertEqual(list(x), FEATURES)
        self.assertTrue(keys.earning_date.is_monotonic_increasing)
        expected = keys.earning_record_id.map(self.e.set_index("earning_record_id").net_earnings)
        pd.testing.assert_series_equal(y, expected, check_names=False)

    def test_future_offer_needs_no_outcomes(self):
        future = self.o[self.o.opportunity_period == "Upcoming"]
        x = prediction_inputs(future, 0.0)
        self.assertEqual(x.shape, (200, 9))
        self.assertTrue(x.fuel_cost_per_km.eq(0).all())

    def test_inconsistent_target(self):
        with self.assertRaisesRegex(ValueError, "Payment mismatch"):
            build(self.e.head(1).assign(net_earnings=9999), self.o, self.p)

    def test_future_link_rejected(self):
        future = self.o.loc[self.o.opportunity_period == "Upcoming", "opportunity_id"].iloc[0]
        with self.assertRaisesRegex(ValueError, "historical"):
            build(self.e.head(1).assign(opportunity_id=future), self.o, self.p)
