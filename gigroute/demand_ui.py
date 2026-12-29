"""Company planning view for the simulated Pune market."""
import joblib
import folium
import pandas as pd
import plotly.express as px
import streamlit as st
from folium.plugins import HeatMap

from .config import AREA_CENTERS, DEMO_DATE, OPEN_END, SHIFT_HOURS
from .demand import MODEL, staffing
from .maps import show


def dashboard(supply):
    st.subheader("Delivery demand forecast")
    st.caption("Simulated Pune market · recorded deliveries across companies. Missing reports count "
               "as zero recorded volume. Unfulfilled orders and unreported work are unknown.")
    if not MODEL.exists():
        st.warning("Run python -m gigroute.demand to prepare the forecast.")
        return
    bundle = joblib.load(MODEL)
    a,b,c = st.columns(3)
    day = a.date_input("Forecast day", DEMO_DATE, min_value=DEMO_DATE, max_value=OPEN_END)
    shift = b.selectbox("Forecast shift", list(SHIFT_HOURS))
    capacity = c.number_input("Deliveries per partner per shift", 1, value=int(bundle["capacity"]))
    if not day:
        return
    plan = staffing(bundle["forecast"], supply, capacity)
    daily = plan.loc[plan.date.eq(pd.Timestamp(day))]
    rows = daily.loc[daily["shift"].eq(shift)].sort_values("volume", ascending=False)
    st.warning(f"Holdout error averaged {bundle['test_mae']:.1f} deliveries per area and shift. "
               "Check local orders before staffing. These estimates do not change vacancies.")
    a,b,c = st.columns(3)
    a.metric("Recorded volume forecast", f"{rows.volume.sum():,.0f}")
    b.metric("Suggested partners", int(rows.partners.sum()))
    c.metric("Local shortfalls", int(rows.gap.sum()))
    st.caption("Each area rounds staffing up using the selected capacity. The default is the historical "
               "median per report. Shortfalls compare with predicted local availability before assignments.")
    view = folium.Map(location=AREA_CENTERS["Deccan"], zoom_start=11)
    peak = max(1, plan.volume.max())
    HeatMap([[*AREA_CENTERS[r.area], r.volume/peak] for r in rows.itertuples()],
            radius=38, blur=25, name="Delivery volume").add_to(view)
    for r in rows.itertuples():
        folium.CircleMarker(AREA_CENTERS[r.area], radius=6, color="#301743", fill=True,
                            fill_opacity=1, fill_color="#ff842e",
                            tooltip=f"{r.area} · {r.volume:.0f} deliveries · {r.partners} partners").add_to(view)
    show(view)
    st.dataframe(rows[["area","volume","partners","predicted_available","gap","active_days"]].round(1)
                 .rename(columns={"area":"Area","volume":"Deliveries","partners":"Suggested",
                                  "predicted_available":"Available","gap":"Shortfall",
                                  "active_days":"Reporting days / 28"}), hide_index=True, width="stretch")
    st.caption("Reporting days count days with records in the 28-day window ending one week before the forecast date.")
    grid = daily.pivot(index="area", columns="shift", values="volume")[list(SHIFT_HOURS)]
    st.plotly_chart(px.imshow(grid, text_auto=".0f", color_continuous_scale=["#25143e","#8548cc","#ff842e"],
                              zmin=0, zmax=peak, title="Expected recorded deliveries by shift"))
    with st.expander("Model comparison"):
        st.write(f"Selected {bundle['winner']} by mean absolute error on 14–20 December 2026. "
                 "The following week was reserved for testing.")
        st.dataframe(pd.DataFrame(list(bundle["validation"].items()), columns=["Method","Validation MAE"]).round(2),
                     hide_index=True)
