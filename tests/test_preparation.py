import unittest

import joblib
import numpy as np
import pandas as pd

from gigroute import workforce_features as wf
from gigroute.prepare import FOLDER, TASKS, TEST_START, encoder, split


class TestWorkforce(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.history = pd.read_csv(wf.DATA / "workforce_history.csv")

    def test_every_window(self):
        original = self.history.copy()
        original["date"] = pd.to_datetime(original.date)
        expected = original.sort_values(wf.KEY).reset_index(drop=True)
        counts = expected[wf.TARGET].to_numpy().reshape(90, 30)
        rates = counts / expected.registered_partner_count.to_numpy().reshape(90, 30)
        actual = wf.build(original.sample(frac=1, random_state=42))
        pd.testing.assert_frame_equal(actual[wf.KEY], expected[wf.KEY].iloc[210:].reset_index(drop=True))
        for matrix, column in [(counts, "prior_count_7d"), (rates, "prior_rate_7d")]:
            windows = np.vstack([matrix[i-7:i].mean(axis=0) for i in range(7, 90)])
            np.testing.assert_allclose(actual[column], windows.ravel())
        self.assertTrue(actual.day_of_week.eq(actual.date.dt.day_of_week).all())
        self.assertTrue(actual.is_weekend.eq(actual.day_of_week >= 5).all())
        self.assertTrue(actual.month.eq(actual.date.dt.month).all())

    def test_missing_day_rejected(self):
        with self.assertRaises(ValueError):
            wf.build(self.history.iloc[1:])

    def test_future_changes(self):
        changed = self.history.copy()
        changed.loc[pd.to_datetime(changed.date) >= TEST_START, wf.TARGET] = 0
        before, after = wf.build(self.history), wf.build(changed)
        earlier = before.date <= TEST_START
        pd.testing.assert_frame_equal(before.loc[earlier, wf.FEATURES], after.loc[earlier, wf.FEATURES])


class TestExports(unittest.TestCase):
    def test_exported_files(self):
        for name, (task, date, categories) in TASKS.items():
            dest = FOLDER / name
            raw = pd.read_csv(FOLDER / f"{name}.csv")
            parts = split(raw, date)
            self.assertLess(parts["train"][date].max(), parts["test"][date].min())
            self.assertEqual(parts["test"][date].nunique(), 18)
            if name == "earnings":
                self.assertTrue(set(parts["train"].opportunity_id).isdisjoint(parts["test"].opportunity_id))
            fitted = joblib.load(dest / "encoder.joblib")
            independent = encoder(task.FEATURES, categories).fit(parts["train"][task.FEATURES])
            expected = {"earnings": (8004, 1996, 31), "workforce": (1950, 540, 25)}[name]
            for i, (label, rows) in enumerate(parts.items()):
                rows = rows.reset_index(drop=True)
                x, y, audit = [pd.read_csv(dest / f"{kind}_{label}.csv") for kind in ("X","y","audit")]
                self.assertEqual(x.shape, (expected[i], expected[2]))
                self.assertTrue(np.isfinite(x.to_numpy()).all())
                self.assertTrue(np.isfinite(y.to_numpy()).all())
                self.assertFalse(set(x.columns) & {task.TARGET, date, "is_simulated", "opportunity_id", "earning_record_id"})
                pd.testing.assert_frame_equal(y, rows[[task.TARGET]])
                pd.testing.assert_frame_equal(audit, rows[audit.columns])
                for transform in (independent, fitted):
                    pd.testing.assert_frame_equal(x, transform.transform(rows[task.FEATURES]).astype(float))
                for key in categories:
                    indicators = x.filter(regex=f"^{key}_")
                    self.assertTrue(indicators.sum(axis=1).eq(1).all())
