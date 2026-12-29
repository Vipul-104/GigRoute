import unittest

import numpy as np
import pandas as pd

from gigroute.train_workforce import REPORT, TEST_START, dataset, score
from gigroute.workforce_prediction import KEY, TARGET, forecast, inputs, shortages


class TestWorkforceModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history, cls.parts = dataset()

    def test_cutoff(self):
        prior = self.history[self.history.date < TEST_START]
        expected = inputs(prior, TEST_START, 14)
        pd.testing.assert_frame_equal(expected, inputs(self.history, TEST_START, 14))
        self.assertEqual(len(expected), 420)
        self.assertTrue(expected.groupby(["area","shift"]).prior_count_7d.nunique().eq(1).all())
        with self.assertRaises(ValueError):
            inputs(prior.iloc[:-1], TEST_START)

    def test_reload(self):
        result = forecast(self.history, TEST_START, 14)
        self.assertTrue(result.predicted_available.between(0, result.registered_partner_count).all())
        saved = pd.read_csv(REPORT / "fixed_14d.csv", parse_dates=["date"])
        matched = result.merge(saved, on=KEY, validate="one_to_one")
        self.assertEqual(len(matched), 420)
        np.testing.assert_allclose(matched.estimate_x, matched.estimate_y)

    def test_scores(self):
        scores = pd.read_csv(REPORT / "metrics.csv")
        for entry in scores.itertuples():
            rows = pd.read_csv(REPORT / f"{entry.mode}.csv", parse_dates=["date"])
            self.assertEqual(len(rows), entry.rows)
            actual = self.parts["test"].set_index(KEY).loc[rows.set_index(KEY).index, TARGET]
            base = "baseline" if entry.mode == "fixed_14d" else "prior_count_7d"
            metrics = score(actual, rows["estimate" if entry.model == "forest" else base])
            for name, value in metrics.items():
                self.assertAlmostEqual(value, getattr(entry, name))

    def test_shared_supply(self):
        supply = forecast(self.history, TEST_START).head(1)
        count = supply.predicted_available.iloc[0]
        offers = pd.DataFrame(dict(opportunity_id=["a","b"], area=supply.area.iloc[0],
                                   shift=supply["shift"].iloc[0], start_datetime=TEST_START,
                                   required_partners=[count, 5], available_vacancies=[1, 2]))
        self.assertEqual(shortages(supply, offers).shortage.tolist(), [5])
        self.assertEqual(shortages(supply, offers, "available_vacancies").shortage.tolist(), [0])
        with self.assertRaises(ValueError):
            shortages(supply, offers.assign(start_datetime=TEST_START + pd.Timedelta(days=1)))
