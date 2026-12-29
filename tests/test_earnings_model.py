import unittest

import joblib
import numpy as np
import pandas as pd

from gigroute.earnings_prediction import MODEL, estimate
from gigroute.train_earnings import DATA, REPORT, FEATURES, TARGET, dataset, windows, scores


class EarningsModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = joblib.load(MODEL)
        cls.parts = dataset()
        cls.upcoming = pd.read_csv(DATA / "opportunities.csv").query("opportunity_period == 'Upcoming'")

    def test_windows(self):
        seen = set()
        for train, valid in windows(self.parts["train"]):
            self.assertLess(train.earning_date.max(), valid.earning_date.min())
            self.assertLess(valid.earning_date.max(), self.parts["test"].earning_date.min())
            self.assertTrue(seen.isdisjoint(valid.opportunity_id))
            seen.update(valid.opportunity_id)
            self.assertEqual(valid.earning_date.nunique(), 10)

    def test_saved_predictions(self):
        test = self.parts["test"]
        self.assertEqual(list(self.model.feature_names_in_), FEATURES)
        pred = self.model.predict(test[FEATURES])
        saved = pd.read_csv(REPORT / "test_predictions.csv")
        self.assertEqual(test.earning_record_id.tolist(), saved.earning_record_id.tolist())
        np.testing.assert_allclose(pred, saved.prediction)
        metrics = pd.read_csv(REPORT / "test_metrics.csv").iloc[0]
        for name, value in scores(test[TARGET], pred).items():
            self.assertAlmostEqual(value, metrics[name])

    def test_fixed_pay_once(self):
        first = estimate(self.upcoming, 2., self.model)
        changed = estimate(self.upcoming.assign(shift_payment=self.upcoming.shift_payment+50), 2., self.model)
        self.assertEqual(len(first), 200)
        np.testing.assert_array_equal(first.predicted_net, changed.predicted_net)
        np.testing.assert_allclose(changed.estimated_take_home-first.estimated_take_home, 50)
        self.assertTrue(np.isfinite(estimate(self.upcoming, 0., self.model).predicted_net).all())

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            estimate(self.upcoming, -1., self.model)
        with self.assertRaises(ValueError):
            estimate(self.upcoming.assign(area=None), 1., self.model)
