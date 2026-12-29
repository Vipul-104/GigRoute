import unittest
from datetime import timedelta

from gigroute import config as cfg


class ConfigTests(unittest.TestCase):
    def test_centers(self):
        self.assertEqual(len(cfg.AREA_CENTERS), 10)
        self.assertEqual(len(set(cfg.AREA_CENTERS.values())), 10)
        for name, point in cfg.AREA_CENTERS.items():
            self.assertTrue(cfg.within_demo_bounds(*point), name)
            self.assertFalse(cfg.within_demo_bounds(*reversed(point)), name)

    def test_bounds(self):
        self.assertTrue(cfg.within_demo_bounds(18.35, 73.60))
        self.assertTrue(cfg.within_demo_bounds(18.75, 74.10))
        self.assertFalse(cfg.within_demo_bounds(18.50, 74.11))
        self.assertFalse(cfg.within_demo_bounds(float("nan"), 73.80))

    def test_shifts(self):
        self.assertEqual(list(cfg.SHIFT_HOURS.values()), [(6, 12), (12, 18), (18, 24)])

    def test_calendar(self):
        days = (cfg.HISTORY_END - cfg.HISTORY_START).days + 1
        self.assertEqual(cfg.HISTORY_END + timedelta(days=1), cfg.DEMO_DATE)
        self.assertEqual((cfg.OPEN_END - cfg.DEMO_DATE).days + 1, 7)
        self.assertEqual(days * len(cfg.AREA_CENTERS) * len(cfg.SHIFT_HOURS), 2700)
