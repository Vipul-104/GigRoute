from unittest import TestCase
from gigroute.planner import Shift, optimise


class Planning(TestCase):
    def test_combinations(self):
        a = Shift("1", "A", "West", 360, 720, 50000)
        b = Shift("2", "B", "East", 720, 1080, 60000)
        c = Shift("3", "C", "West", 1080, 1440, 40000)
        def plan(target, gap=0, limit=720, start=360):
            return optimise([], [c, a, b], target, limit, start, 1440, gap)[0]
        self.assertEqual(plan(50000), [b])
        self.assertEqual(plan(120000), [a, b])
        self.assertEqual(plan(90000, 30), [a, c])
        self.assertEqual(plan(90000, limit=360), [b])
        self.assertEqual(plan(90000, start=720), [b, c])
        self.assertEqual(optimise([a], [b,c], 90000, 720, 360, 1440, 30), ([a,c], None))
        fixed, warning = optimise([a], [b,c], 90000, 300, 360, 1440, 0)
        self.assertEqual(fixed, [a])
        self.assertTrue(warning)
