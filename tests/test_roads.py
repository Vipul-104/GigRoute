from unittest import TestCase
from unittest.mock import patch

from gigroute import roads
from gigroute.config import AREA_CENTERS
from gigroute.planner import Shift


class Routing(TestCase):
    @patch("gigroute.roads.requests.get")
    def test_matrix(self, get):
        a,b = list(AREA_CENTERS.values())[:2]
        get.return_value.json.return_value = dict(code="Ok", distances=[[0,1200],[None,0]],
                                                 durations=[[0,121],[None,0]])
        routes = roads.matrix([a,b])
        self.assertEqual(routes[a,b], roads.Leg(1.2,3))
        self.assertNotIn((b,a), routes)
        get.return_value.json.return_value = {}
        self.assertIsNone(roads.matrix([a,b]))

    def test_cost_transfer_and_fixed(self):
        a = Shift("a","A","West",360,720,50000)
        b = Shift("b","B","East",360,720,51000)
        c = Shift("c","C","East",720,1080,40000)
        d = Shift("d","D","East",1080,1440,40000)
        sites = dict(a=1,b=2,c=2,d=2)
        routes = {(0,1): roads.Leg(1,5), (0,2): roads.Leg(10,25),
                  (1,2): roads.Leg(2,10), (2,2): roads.Leg(0,0)}
        def pick(fixed, options, gap=0):
            return roads.choose(fixed,options,100000,720,360,1440,gap,routes,sites,0,2)
        self.assertEqual(pick([], [a,b])[0], [a])
        self.assertEqual(pick([], [a,b,c])[0], [b,c])
        self.assertEqual(pick([a], [c,d], 350)[0], [a,d])
        self.assertEqual(pick([a], [c,d], 351)[0], [a])
        self.assertTrue(pick([a,c], [b])[2])
