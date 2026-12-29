"""Role-specific views of the existing forecast and reporting data."""
import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

from . import admin, demand, partner
from .config import SHIFT_HOURS
from .intelligence import MODELS


@st.cache_data
def market_forecast(modified):
    bundle = joblib.load(demand.MODEL)
    return bundle["forecast"], bundle["capacity"], bundle["test_mae"]


def market():
    return market_forecast(demand.MODEL.stat().st_mtime_ns)


def partner_summary(db, uid, profile, logs, model, show_range):
    st.markdown("#### Earnings insights")
    if not logs.empty:
        days = logs.groupby("earning_date").total_net_earnings.sum().sort_index()
        st.write(f"Average per reported day **₹{days.mean():,.2f}** · "
                 f"Best day {days.idxmax()} · ₹{days.max():,.2f}")
        if len(days) > 1:
            st.caption(f"Latest reported day {days.index[-1]} · ₹{days.iloc[-1]:,.2f} "
                       f"({days.diff().iloc[-1]:+,.2f} vs {days.index[-2]}).")
    if not profile["available_now"]:
        return
    _, matches = partner.marketplace(db, uid, model)
    if matches.empty:
        st.info("No eligible new shifts within your travel limit.")
        return
    eligible = matches.loc[matches.meets_minimum]
    top = (eligible if len(eligible) else matches).iloc[0]
    with st.container(border=True):
        st.markdown("**Top marketplace match**")
        st.text(f"{top.company_name} · {top.area} · {top.start_datetime} · {top['shift']}")
        st.write(f"**₹{top.estimated_take_home:,.2f}** estimated take-home before commuting "
                 f"· {top.distance_km:.1f} km straight-line pickup")
        st.caption(f"{len(eligible)} of {len(matches)} available matches meet your per-shift minimum. "
                   "Ranking considers pay, pickup distance, preferred area and working time.")
        show_range(top, profile["minimum_expected_earnings"])
        if demand.MODEL.exists():
            forecast, _, error = market()
            row = forecast.loc[forecast.area.eq(top.area) & forecast['shift'].eq(top['shift'])
                               & forecast.date.eq(pd.Timestamp(top.start_datetime).normalize())]
            if not row.empty:
                st.caption(f"Area forecast across companies · {row.volume.iloc[0]:.0f} recorded deliveries "
                           f"for this shift. Average test error {error:.1f}. Individual workloads vary.")
        st.caption("Open Daily plan to compare travel costs and check breaks before applying.")


def company_summary(sites, offers, supply):
    if not demand.MODEL.exists():
        st.info("Delivery forecast unavailable. Use Workforce to check supply.")
        return
    forecast, capacity, error = market()
    plan = demand.staffing(forecast, supply, capacity)
    st.markdown("#### Weekly staffing outlook")
    left, right = st.columns(2)
    area = left.selectbox("Warehouse area", sorted({s["area"] for s in sites}), key="outlook_area")
    shift = right.selectbox("Working shift", list(SHIFT_HOURS), key="outlook_shift")
    rows = plan.loc[plan.area.eq(area) & plan['shift'].eq(shift)].sort_values("date").copy()
    own = [o for o in offers if o["status"]=="Published" and o["area"]==area and o["shift"]==shift]
    rows["Published requirement"] = [
        sum(o["required_partners"] for o in own if pd.Timestamp(o["start_datetime"]).date()==d.date())
        for d in rows.date]
    rows["Day"] = rows.date.dt.strftime("%a %d %b")
    peak = rows.loc[rows.volume.idxmax()]
    st.write(f"Peak recorded volume forecast · **{peak.Day}** · {peak.volume:.0f} deliveries "
             f"· {peak.partners} suggested partners across the area.")
    tight = rows.loc[rows.gap.idxmax()]
    if tight.gap:
        st.warning(f"Largest estimated area shortfall on {tight.Day} · {tight.gap} partners. "
                   "Review local coverage in Workforce.")
    else:
        st.caption("Forecast availability covers the estimated area workload on all seven days.")
    chart = rows.rename(columns={"partners":"Area need","predicted_available":"Area supply"})
    fig = px.bar(chart, x="Day", y=["Area need","Area supply","Published requirement"],
                 barmode="group", color_discrete_sequence=["#ff822e","#bb93ff","#39bba5"],
                 labels={"value":"Partners","variable":"","Day":""})
    fig.update_layout(height=340, legend_orientation="h", margin=dict(t=10,b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Simulated area need uses {capacity:g} deliveries per partner. Volume test error averages "
               f"{error:.1f} deliveries. Published requirement covers only your company. "
               "Area supply is shared and does not account for assignments. Do not add the two demand figures.")


def monitoring(db, uid):
    reports = admin.pay_errors(db, uid)
    st.subheader("Model performance")
    st.markdown("#### Simulated holdout benchmarks")
    path = MODELS.parent / "docs/intelligence/evaluation.csv"
    a,b,c = st.columns(3)
    if path.exists():
        scores = pd.read_csv(path).set_index(["task","version"])
        for panel, key, label, unit in [(a, ("pay","selected"), "Pay error", "₹"),
                                        (b, ("supply","deployed"), "Supply error", "")]:
            row = scores.loc[key]
            panel.metric(label, f"{unit}{row.MAE:.2f}")
            panel.caption(f"{int(row.rows):,} cases · {row.coverage:.1%} within predicted range")
    else:
        st.info("Pay and supply evaluation file unavailable.")
    if demand.MODEL.exists():
        forecast, _, error = market()
        c.metric("Delivery volume error", f"{error:.2f}")
        c.caption(f"{len(forecast)} area and shift cases · seven-day test")
    st.caption("Mean absolute errors use rupees per shift, available partners and recorded deliveries respectively. "
               "Supply and delivery outcomes have no ongoing observation feed.")
    st.markdown("#### Application estimates vs reported pay")
    if reports.empty:
        st.info("Waiting for completed reports from applications with a saved estimate.")
        return
    st.caption("Only matched self-reports are included. Positive bias means estimates exceeded reported take-home. "
               "These comparisons exclude commute estimates and may reflect changes in shift terms.")
    st.dataframe(reports, hide_index=True, width="stretch")
