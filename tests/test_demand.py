from unittest import TestCase

import joblib
import pandas as pd
from streamlit.testing.v1 import AppTest

from gigroute import demand
from gigroute.company_ui import forecast_grid


class Demand(TestCase):
    def test_history_and_horizon(self):
        logs = pd.read_csv(demand.DATA / "historical_earnings.csv")
        history = demand.prepare(logs)
        self.assertEqual(len(history), 2700)
        self.assertEqual(history.deliveries.sum(), logs.completed_deliveries.sum())
        self.assertEqual(history.reports.gt(0).sum(), 1525)
        with self.assertRaises(ValueError):
            demand.prepare(pd.concat([logs, logs.head(1)]))
        before = demand.features(history)
        history.loc[history.date >= history.date.max()-pd.Timedelta(days=6), "deliveries"] = 99999
        after = demand.features(history)
        cols = ["last_week","volume_28d","active_days"]
        pd.testing.assert_frame_equal(before.iloc[-420:-210][cols], after.iloc[-420:-210][cols])

    def test_staffing(self):
        bundle = joblib.load(demand.MODEL)
        forecast = bundle["forecast"]
        self.assertEqual(len(forecast), 210)
        self.assertFalse(forecast.duplicated(demand.KEY).any())
        supply = forecast[demand.KEY].assign(predicted_available=1)
        plan = demand.staffing(forecast.assign(volume=14), supply, 13)
        self.assertTrue(plan.gap.eq(1).all())
        with self.assertRaises(ValueError):
            demand.staffing(forecast, supply, 0)

    def test_dashboard(self):
        ui = AppTest.from_string("from gigroute.company_ui import forecast_grid\n"
                                 "from gigroute.demand_ui import dashboard\n"
                                 "dashboard(forecast_grid())", default_timeout=40).run()
        self.assertFalse(ui.exception or ui.error)
        self.assertEqual(len(ui.metric), 3)
        ui.selectbox[0].select("Evening").run()
        self.assertFalse(ui.exception or ui.error)
