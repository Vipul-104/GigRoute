import unittest

import joblib
import numpy as np
import pandas as pd

from gigroute import intelligence as ai, maps, train_earnings as pay
from gigroute.earnings_prediction import estimate
from gigroute.workforce_prediction import forecast, TARGET
from gigroute.train_intelligence import REPORT
from gigroute.prepare import TEST_START


class IntelligenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.offers = pd.read_csv(pay.DATA / "opportunities.csv")
        cls.future = cls.offers.query("opportunity_period == 'Upcoming'").copy()
        cls.metrics = pd.read_csv(REPORT / "evaluation.csv").set_index(["task", "version"])

    def test_pay_replay(self):
        test = pay.dataset()["test"].merge(self.offers[["opportunity_id", "incentive_threshold_orders",
                                                        "shift_payment"]], on="opportunity_id")
        inputs = test[pay.FEATURES + ["incentive_threshold_orders"]]
        bundle = joblib.load(ai.PAY)
        self.assertFalse(set(bundle["model"].feature_names_in_) & {"net_earnings","shift_payment","earning_date"})
        pred = ai.point(bundle, inputs)
        metrics = self.metrics.loc["pay","selected"]
        self.assertAlmostEqual(np.abs(test.net_earnings - pred).mean(), metrics.MAE)
        self.assertLess(metrics.MAE, self.metrics.loc[("pay", "original"), "MAE"])
        low, high, risk = ai.bands(bundle, pred, test.shift_payment)
        final = test.net_earnings + test.shift_payment
        self.assertAlmostEqual(final.between(low, high).mean(), metrics.coverage)
        self.assertEqual(((risk >= .1) & (final < 0)).sum(), metrics.final_losses_flagged)
        self.assertEqual(len(bundle["errors"]), sum(len(v) for _, v in pay.windows(pay.dataset()["train"])))

    def test_pay_and_unknown_company(self):
        sample = self.future.assign(company_id="Unseen")
        old = estimate(sample, 2.)
        changed = estimate(sample.assign(shift_payment=sample.shift_payment + 100), 2.)
        self.assertTrue(old.limited_history.all())
        for field in ("pay_low", "pay_high", "estimated_take_home"):
            np.testing.assert_allclose(changed[field] - old[field], 100)
        self.assertTrue(old.estimated_take_home.between(old.pay_low, old.pay_high).all())
        self.assertTrue((changed.downside <= old.downside).all())
        harder = estimate(sample.assign(incentive_threshold_orders=sample.incentive_threshold_orders+4), 2.)
        self.assertFalse(old.predicted_net.equals(harder.predicted_net))

    def test_supply_range(self):
        history = pd.read_csv(pay.DATA / "workforce_history.csv", parse_dates=["date"])
        grid = forecast(history[history.date < TEST_START], TEST_START, 14)
        self.assertTrue(grid.predicted_available.between(grid.low_supply, grid.high_supply).all())
        self.assertTrue(grid.low_supply.ge(0).all())
        self.assertTrue(grid.high_supply.le(grid.registered_partner_count).all())
        joined = grid.merge(history[["area","shift","date",TARGET]], on=["area","shift","date"])
        self.assertAlmostEqual(joined[TARGET].between(joined.low_supply, joined.high_supply).mean(),
                               self.metrics.loc[("supply","deployed"), "coverage"])

    def test_pickup_tradeoffs(self):
        choices = pd.DataFrame(dict(rank=[1,2], estimated_take_home=[500., 490.],
                                    distance_km=[9., 1.], shift_hours=[4,6]))
        self.assertEqual(maps.order_pickups(choices, 2, "Highest take-home").iloc[0].after_pickup, 488.)
        self.assertEqual(maps.order_pickups(choices, 2, "Highest hourly pay").iloc[0].per_hour, 120.5)
        self.assertEqual(maps.order_pickups(choices, 2, "Nearest pickup").iloc[0].distance_km, 1.)
        self.assertNotIn("after_pickup", choices)

