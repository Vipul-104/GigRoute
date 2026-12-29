"""Pune map views. No partner coordinates in company map layers."""
import math

import folium
import pandas as pd
import plotly.graph_objects as go
from folium.plugins import HeatMap
import requests
import streamlit as st
from streamlit_folium import st_folium

from .roads import route
from . import company, partner, recommendation
from .config import AREA_CENTERS, SHIFT_HOURS, within_demo_bounds


def location(row):
    return row["latitude"], row["longitude"]


def base(center, radius):
    view = folium.Map(location=center, zoom_start=12, control_scale=True, tiles=None)
    folium.TileLayer("OpenStreetMap", name="Pune streets").add_to(view)
    folium.Circle(center, radius=1000*radius, color="#ff842e", fill=True,
                  fill_opacity=.06, tooltip=f"{radius:g} km radius").add_to(view)
    return view


def show(view):
    view.fit_bounds(view.get_bounds(), max_zoom=15, padding=(24, 24))
    folium.LayerControl(position="topright").add_to(view)
    st_folium(view, height=510, use_container_width=True, returned_objects=[])


def staffing_grid(forecasts, offers):
    """Sum each company's open plans once per shared area, day and shift."""
    keys = ["area", "date", "shift"]
    grid = forecasts.copy()
    published = pd.DataFrame([o for o in offers if o["status"] == "Published"])
    if published.empty:
        grid["required"] = 0
    else:
        published["date"] = pd.to_datetime(published.start_datetime).dt.normalize()
        demand = published.groupby(keys).required_partners.sum().rename("required")
        grid = grid.join(demand, on=keys, validate="one_to_one")
        grid["required"] = grid.required.fillna(0).astype(int)
    grid["gap"] = (grid.required - grid.predicted_available).clip(lower=0)
    grid["low_supply_gap"] = (grid.required - grid.low_supply).clip(lower=0)
    return grid


def staffing_calendar(grid, area, supply_field):
    rows = grid[grid.area == area]
    supply = rows.pivot(index="date", columns="shift", values=supply_field)[list(SHIFT_HOURS)]
    required = rows.pivot(index="date", columns="shift", values="required")[list(SHIFT_HOURS)]
    balance = supply - required
    st.markdown(f"#### {area} · 14-day staffing calendar")
    st.caption("Each cell shows forecast supply minus your published requirements. "
               "Orange means a shortfall. Violet means forecast capacity remains. Hover for details.")
    limit = max(1, abs(balance.to_numpy()).max())
    chart = go.Figure(go.Heatmap(
        x=list(balance.columns), y=balance.index.strftime("%a %d %b").tolist(),
        z=balance.to_numpy(), texttemplate="%{z:+d}", textfont=dict(color="white"),
        customdata=required.to_numpy(), hovertext=supply.to_numpy().astype(str),
        hovertemplate="%{y} · %{x}<br>Supply %{hovertext}<br>Required %{customdata}<br>Balance %{z:+d}<extra></extra>",
        colorscale=[[0, "#b9460c"], [.5, "#25202e"], [1, "#7550bc"]],
        zmin=-limit, zmax=limit, showscale=False, xgap=3, ygap=3))
    chart.update_yaxes(autorange="reversed", type="category")
    chart.update_xaxes(side="top")
    chart.update_layout(height=460, margin=dict(l=0, r=0, t=30, b=0))
    st.plotly_chart(chart, width="stretch")


def supply(db, uid, sites, wid, forecasts):
    site = next(s for s in sites if s["warehouse_id"] == wid)
    st.markdown("#### Partner supply and staffing gaps")
    left, right = st.columns(2)
    day = left.selectbox("Forecast day", forecasts.date.dt.date.unique())
    shift = right.selectbox("Forecast shift", list(SHIFT_HOURS))
    radius = site["required_radius_km"]
    counts = company.nearby(db, uid, wid, radius, shift)
    grid = staffing_grid(forecasts, company.listings(db, uid))
    rows = grid[(grid.date.dt.date == day) & (grid["shift"] == shift)]
    local = rows.loc[rows.area == site["area"]].iloc[0]
    a, b, c, d = st.columns(4)
    a.metric(f"Available now · {radius:g} km", counts["total"])
    b.metric(f"{site['area']} forecast", int(local.predicted_available))
    c.metric("Area requirement", int(local.required))
    d.metric("Forecast shortfall", int(local.gap))
    st.caption(f"Nearby count uses {shift.lower()} preferences and travel limits. "
               f"{counts['area_center']} use approximate home-area centers. Forecasts cover whole areas "
               "and are compared with your published staffing requirements, independently of the radius.")
    scenario = st.radio("Map scenario", ["Expected supply", "Low supply"], horizontal=True)
    gap_field = "low_supply_gap" if scenario == "Low supply" else "gap"
    supply_field = "low_supply" if scenario == "Low supply" else "predicted_available"
    st.write(f"**{site['area']}** · {local.low_supply}–{local.high_supply} partners in the forecast range. "
             f"At the low end you would need {local.low_supply_gap} more.")
    st.caption("The range covered 86% of simulated area and shift observations. "
               "The low scenario changes map supply and gaps, not published staffing requirements.")
    focus = st.toggle("Focus on selected pickup")
    view = base(location(site), radius)
    layer = folium.FeatureGroup(name="Area forecasts").add_to(view)
    for s in sites:
        if focus and s["warehouse_id"] != wid:
            continue
        color = "orange" if s["warehouse_id"] == wid else "blue"
        folium.Marker(location(s), tooltip=s["area"] + " pickup",
                      icon=folium.Icon(color=color)).add_to(view)
    visible = rows.loc[rows.area == site["area"]] if focus else rows
    gaps = visible.loc[visible[gap_field] > 0].sort_values(gap_field, ascending=False)
    if not gaps.empty:
        largest = gaps.iloc[0]
        st.warning(f"Largest visible gap · {largest.area} needs {largest[gap_field]} more partners for {shift.lower()}.")
        heat = [[*AREA_CENTERS[r.area], getattr(r, gap_field) / largest[gap_field]] for r in gaps.itertuples()]
        HeatMap(heat, name="Shortage heatmap", radius=38, blur=24, min_opacity=.3,
                gradient={.2:"#8b5cf6", .6:"#ff9c40", 1:"#ef3b21"}).add_to(view)
    else:
        st.info("No staffing gap for the visible areas under this scenario.")
    for row in visible.itertuples():
        short = getattr(row, gap_field)
        color = "#ff7226" if short else "#ad85ff"
        folium.CircleMarker(AREA_CENTERS[row.area], radius=9+1.8*math.sqrt(getattr(row, supply_field)),
                            fill=True, fill_opacity=.52, color=color,
                            tooltip=f"{row.area} · {getattr(row, supply_field)} supply · "
                                    f"{row.required} required · {short} short").add_to(layer)
    st.caption("Orange circles indicate shortages. Larger circles mean higher predicted supply. "
               "Pins mark your pickups. Partner locations stay private.")
    show(view)
    staffing_calendar(grid, site["area"], supply_field)
    st.markdown("#### Area comparison")
    st.dataframe(rows[["area","low_supply","predicted_available","high_supply","required","gap","low_supply_gap"]]
                 .sort_values(gap_field, ascending=False)
                 .rename(columns={"area":"Area","predicted_available":"Forecast","required":"Required",
                                  "low_supply":"Low","high_supply":"High","gap":"Gap","low_supply_gap":"Low supply gap"}),
                 hide_index=True, width="stretch")


gps = st.components.v2.component("gigroute_position", html="<button>Get or refresh location</button>",
    js="""
    export default function({parentElement, setStateValue}) {
        const button = parentElement.querySelector('button');
        button.onclick = () => {
            const finish = value => {
                button.disabled = false;
                if (button.isConnected) setStateValue('reading', value);
            };
            if (!navigator.geolocation) return finish('unsupported');
            button.disabled = true;
            navigator.geolocation.getCurrentPosition(
                p => finish([p.coords.latitude, p.coords.longitude]),
                () => finish('unavailable'), {timeout:10000, maximumAge:0});
        };
    }
    """)


def preview(profile, reading):
    if (profile["location_consent"] is True and isinstance(reading, list)
            and len(reading) == 2 and all(type(v) in (int, float) for v in reading)
            and within_demo_bounds(*reading)):
        return dict(profile, latitude=reading[0], longitude=reading[1])
    return None


def start_choice(p):
    modes = ["Manual area"]
    if p["location_consent"]:
        modes += ["Saved profile", "Browser GPS"]
    else:
        st.caption("To enable GPS, grant location consent in Availability.")
    mode = st.radio("Start from", modes, horizontal=True)
    if mode == "Saved profile":
        return p, None
    if mode == "Browser GPS":
        st.caption("Each click sends one reading to this app for a temporary preview. "
                   "Use localhost or HTTPS. Visible map tiles load from OpenStreetMap.")
        result = gps(key="gps_preview", on_reading_change=lambda: None)
        reading = getattr(result, "reading", None)
        current = preview(p, reading)
        if current:
            return current, None
        if reading is not None:
            st.warning("Location unavailable or outside Pune. Using the manual area.")
    areas = list(AREA_CENTERS)
    return p, st.selectbox("Manual starting area", areas, index=areas.index(p["home_area"]))


def order_pickups(ranked, rate, priority):
    # Only the trip to pickup is extra. Delivery expenses are in the model.
    result = ranked.assign(after_pickup=ranked.estimated_take_home - ranked.distance_km * rate)
    result["per_hour"] = result.after_pickup / result.shift_hours
    field = {"Best match": "rank", "Highest hourly pay": "per_hour",
             "Highest take-home": "after_pickup", "Nearest pickup": "distance_km"}[priority]
    return result.sort_values(field, ascending=field in ("rank", "distance_km"), kind="stable")


def review_pickup(oid):
    st.session_state["map_shift"] = oid
    st.session_state["partner_nav"] = "Marketplace"


def trip(db, uid, p, model):
    if not p["available_now"]:
        st.info("Mark yourself available in Availability to map eligible shifts.")
        return
    st.markdown("#### Compare pickups")
    p, area = start_choice(p)
    start, source = recommendation.origin(p, area)
    limit = p["maximum_travel_distance_km"]
    st.caption(f"{source} · {limit:g} km travel limit · Preview only. Marketplace uses your profile.")
    listings = partner._open(db, partner.owner(db, uid))
    ranked = recommendation.recommend(p, listings, manual_area=area, model=model())
    view = base(start, limit)
    folium.Marker(start, tooltip="Starting point", icon=folium.Icon(color="green")).add_to(view)
    if ranked.empty:
        st.info("No eligible shifts within your travel limit.")
        show(view)
        return
    first, second = st.columns(2)
    priority = first.selectbox("Prioritize", ["Best match", "Highest hourly pay", "Highest take-home", "Nearest pickup"])
    days = pd.to_datetime(ranked.start_datetime).dt.strftime("%Y-%m-%d")
    date = second.selectbox("Shift day", ["All dates", *sorted(days.unique())])
    if date != "All dates":
        ranked = ranked.loc[days == date]
    rate = p["fuel_cost_per_km"]
    ranked = order_pickups(ranked, rate, priority)
    st.caption("Pay sorting deducts one straight-line trip to pickup at your saved operating rate. "
               "Hourly pay uses shift hours only. Best match retains your original marketplace score.")
    points = listings.set_index("opportunity_id")
    labels = {r.opportunity_id: f"₹{r.after_pickup:.0f} after pickup · {r.warehouse_name} · {r.start_datetime} · {r.opportunity_id}"
              for r in ranked.itertuples()}
    selected = st.selectbox("Recommended shift", list(labels), format_func=labels.get)
    row = ranked.set_index("opportunity_id").loc[selected]
    end = location(points.loc[selected])
    a, b, c = st.columns(3)
    a.metric("Estimated take-home", f"₹{row.estimated_take_home:,.2f}")
    b.metric("Straight-line pickup", f"{row.distance_km:.2f} km")
    c.metric("Open positions", int(row.available_vacancies))
    st.write(f"**₹{row.after_pickup:,.2f} after pickup** · ₹{row.per_hour:,.2f} per shift hour · "
             f"₹{row.distance_km * rate:,.2f} estimated one-way cost")
    st.caption(f"Range after pickup ₹{row.pay_low-row.distance_km*rate:,.0f} to "
               f"₹{row.pay_high-row.distance_km*rate:,.0f} based on historical simulation errors.")
    if row.pay_low < row.distance_km * rate:
        st.warning("Lower-end earnings could be negative after pickup.")
    if row.limited_history:
        st.caption("Limited history for this company or these shift terms.")
    st.button("Review in Marketplace", on_click=review_pickup, args=(selected,), type="primary")
    alternatives = folium.FeatureGroup(name="Other pickups").add_to(view)
    for r in ranked.drop_duplicates("warehouse_id").itertuples():
        if r.warehouse_id == row.warehouse_id:
            continue
        folium.Marker(location(points.loc[r.opportunity_id]),
                      tooltip=f"{r.area} · {r.distance_km:.2f} km · ₹{r.after_pickup:.0f} after pickup · ₹{r.per_hour:.0f}/h",
                      icon=folium.Icon(color="purple")).add_to(alternatives)
    folium.Marker(end, tooltip=f"Selected · {row.area} · ₹{row.after_pickup:.0f} after pickup",
                  icon=folium.Icon(color="orange", icon="star")).add_to(view)
    folium.PolyLine([start, end], color="#ff822e", dash_array="7 8", weight=3,
                    tooltip="Straight-line distance").add_to(view)
    st.text(row.explanation)
    st.caption("Orange marks the selected pickup. Purple shows the first shift at each other pickup in the chosen order. "
               "Requesting a route shares the start and pickup "
               "coordinates with the public OSRM server. Driving estimates exclude live traffic.")
    if st.button("Share both points and estimate road trip"):
        result = route(start, end)
        if result:
            km, minutes, path = result
            st.success(f"OSRM driving estimate · {km:.2f} km · {minutes:.1f} min")
            st.write(f"After road pickup cost **₹{row.estimated_take_home-km*rate:,.2f}** "
                     f"using ₹{km*rate:,.2f} for one-way travel.")
            folium.PolyLine(path, weight=5, color="#ad85ff").add_to(view)
        else:
            st.warning("Road route unavailable. Only straight-line distance is shown.")
    show(view)
