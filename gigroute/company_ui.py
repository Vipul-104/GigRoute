"""Company portal for approved users."""
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st
from geopy.distance import geodesic

from . import company as api
from .config import AREA_CENTERS, DEMO_DATE, SHIFT_HOURS


@st.cache_data(show_spinner="Calculating simulated area forecasts")
def forecast_grid():
    """Return the deployed forecasts with historical supply ranges."""
    from .workforce_prediction import DATA, forecast
    return forecast(pd.read_csv(DATA / "workforce_history.csv"), DEMO_DATE, 14)


def save(message, action, *args):
    action(*args)
    st.session_state["company_message"] = message
    st.rerun()


def site_picker(sites, key, current=None):
    labels = {s["warehouse_id"]: f'{s["warehouse_name"]} · {s["area"]} · {s["warehouse_id"]}' for s in sites}
    index = list(labels).index(current) if current else 0
    return st.selectbox("Warehouse", list(labels), index=index, format_func=labels.get, key=key)


def overview(sites, offers, apps):
    live = [o for o in offers if o["status"] == "Published"]
    metrics = [("Warehouses",len(sites)), ("Published shifts",len(live)),
               ("Open positions",sum(o["available_vacancies"] for o in live)),
               ("Awaiting review",sum(a["status"]=="Pending" for a in apps))]
    for col, (label, value) in zip(st.columns(4), metrics):
        col.metric(label, value, border=True)
    if sites:
        from .insights import company_summary
        company_summary(sites, offers, forecast_grid())
    if not sites:
        st.info("Start in Warehouses. Add a pickup site, check its workforce, then publish a shift.")
    elif not live:
        st.info("No published shifts. Use Opportunities to add a listing.")
    else:
        frame = pd.DataFrame(live)
        left, right = st.columns([3,2])
        totals = frame.groupby("area",as_index=False)[["required_partners","available_vacancies"]].sum()
        chart = px.bar(totals.rename(columns={"required_partners":"Required","available_vacancies":"Open"}),
                       x="area", y=["Required","Open"], barmode="group",
                       color_discrete_sequence=["#166864","#e99441"], title="Staffing across published shifts",
                       labels={"area":"Area","value":"Positions","variable":"Status"})
        left.plotly_chart(chart, width="stretch")
        right.markdown("#### Next shifts")
        right.dataframe(frame[["start_datetime","warehouse_name","available_vacancies"]].head(6),
                        hide_index=True, width="stretch")
    if apps:
        st.markdown("#### Application outcomes")
        st.dataframe(pd.DataFrame(apps).groupby(["warehouse_name","status"]).size()
                     .reset_index(name="Applications"), hide_index=True, width="stretch")


def warehouses(db, uid, sites):
    if sites:
        st.dataframe(pd.DataFrame(sites)[["warehouse_name","area","latitude","longitude","required_radius_km"]],
                     hide_index=True, width="stretch")
    edit = sites and st.radio("Site action", ["Add","Edit"], horizontal=True) == "Edit"
    wid = site_picker(sites, "edit_site") if edit else None
    site = next((s for s in sites if s["warehouse_id"]==wid), {})
    areas = list(AREA_CENTERS)
    area = st.selectbox("Pickup area", areas, index=areas.index(site.get("area",areas[0])), key=f"area_{wid}")
    lat, lon = AREA_CENTERS[area]
    if site.get("area")==area:
        lat, lon = site["latitude"], site["longitude"]
    with st.form(f"warehouse_{wid}_{area}"):
        name = st.text_input("Warehouse name", site.get("warehouse_name",""), max_chars=80)
        a,b,c = st.columns(3)
        lat = a.number_input("Latitude",value=lat,format="%.6f",step=.0001)
        lon = b.number_input("Longitude",value=lon,format="%.6f",step=.0001)
        radius = c.number_input("Search radius (km)",.1,value=site.get("required_radius_km",5.))
        st.caption("New sites default to the approximate area center. Enter the pickup coordinates before saving.")
        if st.form_submit_button("Save warehouse",type="primary"):
            save("Warehouse saved.",api.save_site,db,uid,name,area,lat,lon,radius,wid)


def workforce(db, uid, sites):
    wid = site_picker(sites,"workforce_site")
    site = next(s for s in sites if s["warehouse_id"]==wid)
    if geodesic(AREA_CENTERS[site["area"]],(site["latitude"],site["longitude"])).km > 2:
        st.warning("This pickup point is over 2 km from the reference center. Check its area and coordinates.")
    left,right = st.columns(2)
    with left:
        st.markdown("#### Nearby availability now")
        radius = st.number_input("Radius (km)",.1,value=site["required_radius_km"],
                                 key=f"radius_{wid}_{site['required_radius_km']}")
        shift = st.selectbox("Preferred shift",["All",*SHIFT_HOURS])
        strict = st.checkbox("Only partners who prefer this area")
        counts = api.nearby(db,uid,wid,radius,None if shift=="All" else shift,strict)
        st.metric("Available within travel limits", counts["total"], border=True)
        st.caption(f"Straight-line estimates. {counts['area_center']} use approximate area centers. "
                   "Shift preferences do not confirm attendance.")
        if shift=="All":
            st.bar_chart(pd.Series(counts["by_shift"], name="Partners"), color="#166864")
    with right:
        st.markdown(f"#### {site['area']} · area forecast")
        day = st.date_input("Forecast date",DEMO_DATE,min_value=DEMO_DATE,max_value=DEMO_DATE+timedelta(days=13))
        plan = api.area_plan(db,uid,site["area"],day,forecast_grid())
        st.dataframe(plan.rename(columns={"predicted_available":"Forecast","low_supply":"Low","high_supply":"High",
                                         "required":"Required","gap":"Gap"}),
                     width="stretch")
        st.caption("Required sums your published shifts across this area. Forecast uses historical home-area "
                   "supply, independent of radius. Simulated 14-day test error averaged 3.04 partners.")
        period = st.selectbox("Plan a shift", list(SHIFT_HOURS))
        extra = st.number_input("Additional positions to plan",min_value=0,value=0)
        row = plan.loc[period]
        gap = max(0,int(row.required)+extra-int(row.predicted_available))
        st.metric("Potential shortfall including planned positions", gap, border=True)
        low_gap = max(0, int(row.required) + extra - int(row.low_supply))
        st.caption(f"If availability drops to {int(row.low_supply)}, the shortfall would be {low_gap}. "
                   "The range covered 86% of simulated area and shift observations in the 14-day test.")


def opportunities(db, uid, sites, offers):
    live = [o for o in offers if o["status"]=="Published"]
    if offers:
        st.dataframe(pd.DataFrame(offers)[["opportunity_id","warehouse_name","start_datetime","status",
                     "required_partners","available_vacancies","applications"]],hide_index=True,width="stretch")
    action = st.radio("Listing action", ["Publish","Edit","Deactivate"] if live else ["Publish"],horizontal=True)
    row = {}
    if action!="Publish":
        options = {o["opportunity_id"]:o for o in live}
        oid = st.selectbox("Published listing",list(options),
            format_func=lambda i:f"{options[i]['warehouse_name']} · {options[i]['start_datetime']} · {i}")
        row = options[oid]
        if action=="Deactivate":
            st.warning("Closing removes all vacancies and rejects pending applications. Accepted applications remain.")
            if st.checkbox("Confirm closure",key=f"confirm_{oid}") and st.button("Close listing"):
                save("Listing closed.",api.close_listing,db,uid,oid)
            return
    oid = row.get("opportunity_id")
    with st.form(f"offer_{oid}", clear_on_submit=not oid):
        wid = site_picker(sites,f"offer_site_{oid}",row.get("warehouse_id"))
        a,b,c = st.columns(3)
        day = a.date_input("Shift date",date.fromisoformat(row["start_datetime"][:10]) if oid else DEMO_DATE,
                           min_value=DEMO_DATE)
        shift = b.selectbox("Shift",list(SHIFT_HOURS),index=list(SHIFT_HOURS).index(row.get("shift","Morning")))
        hours = c.selectbox("Hours",[4,5,6],index=row.get("shift_hours",6)-4)
        pay = a.number_input("Per delivery (₹)",0.,value=row.get("payment_per_delivery",30.))
        fixed = b.number_input("Fixed shift pay (₹)",0.,value=row.get("shift_payment",0.))
        orders = c.number_input("Estimated orders/hour",.01,value=row.get("estimated_orders_per_hour",3.))
        bonus = a.number_input("Bonus (₹)",0.,value=row.get("incentive_amount",0.))
        threshold = b.number_input("Orders for bonus",0,value=row.get("incentive_threshold_orders",0))
        km = c.number_input("Average km per delivery",.01,value=row.get("average_delivery_distance_km",3.))
        required = a.number_input("Required partners",1,value=row.get("required_partners",6))
        vacancies = b.number_input("Open vacancies",1,value=row.get("available_vacancies",6))
        st.caption("Pune time · Morning 06:00, Afternoon 12:00, Evening 18:00. Forecasts cover the first 14 demo days.")
        if st.form_submit_button("Save changes" if oid else "Publish shift",type="primary"):
            save("Listing saved.",api.publish,db,uid,wid,day,shift,hours,pay,fixed,orders,bonus,
                 threshold,required,vacancies,km,oid)


def applications(db, uid, apps):
    st.button("Refresh applications")
    if not apps:
        st.info("No applications received yet.")
        return
    st.dataframe(pd.DataFrame(apps),hide_index=True,width="stretch")
    pending = {a["application_id"]:a for a in apps if a["status"]=="Pending"}
    if not pending:
        accepted = sum(a["status"] == "Accepted" for a in apps)
        st.info(f"No pending applications. Accepted so far: {accepted}. "
                "Review and decision controls appear when a new application is pending.")
        return
    aid = st.selectbox("Review application",list(pending),format_func=lambda i:f"{i} · {pending[i]['partner_name']} · {pending[i]['warehouse_name']}")
    item = pending[aid]
    st.text(f"{item['warehouse_name']} · {item['start_datetime']} · {item['available_vacancies']} open")
    st.caption("Accepting the last vacancy fills the shift and rejects other pending applications.")
    a,b = st.columns(2)
    if a.button("Accept application",type="primary",key=f"accept_{aid}"):
        save("Application accepted.",api.review,db,uid,aid,"Accepted")
    if b.button("Reject application",key=f"reject_{aid}"):
        save("Application rejected.",api.review,db,uid,aid,"Rejected")


def dashboard(db, uid):
    from . import demo_companies

    company = api.profile(db, uid)
    managed = demo_companies.choices(db, uid)
    if managed:
        names = {company["company_id"]: company["company_name"] + " · My business"}
        names.update({r["company_id"]: f"{r['company_name']} · {r['pending']} pending" for r in managed})
        selected = st.selectbox("Manage company", list(names), format_func=names.get)
        if selected != company["company_id"]:
            uid = demo_companies.Workspace(uid, selected)
            company = api.profile(db, uid)
    st.subheader("Company account")
    st.text(company["company_name"])
    st.caption(f"Approved · {company['company_type']} · Simulated dates from {DEMO_DATE:%d %b %Y}")
    section = st.radio("Workspace",["Overview","Supply map","Demand forecast","Profile","Warehouses","Workforce","Opportunities","Applications"],
                       key="company_nav_"+company["company_id"], horizontal=True)
    if "company_message" in st.session_state:
        st.success(st.session_state.pop("company_message"))
    sites = api.sites(db,uid)
    try:
        if section=="Overview":
            overview(sites,api.listings(db,uid),api.applications(db,uid))
        elif section=="Profile":
            with st.form("profile"):
                name = st.text_input("Company name",company["company_name"],max_chars=80)
                category = st.selectbox("Category",api.TYPES,index=api.TYPES.index(company["company_type"]))
                if st.form_submit_button("Save profile",type="primary"):
                    save("Profile saved.",api.update_profile,db,uid,name,category)
        elif section=="Warehouses":
            warehouses(db,uid,sites)
        elif section=="Applications":
            applications(db,uid,api.applications(db,uid))
        elif section=="Demand forecast":
            from .demand_ui import dashboard
            dashboard(forecast_grid())
        elif not sites:
            st.info("Register a warehouse first in Warehouses.")
        elif section=="Supply map":
            from .maps import supply
            supply(db,uid,sites,site_picker(sites,"map_site"),forecast_grid())
        elif section=="Workforce":
            workforce(db,uid,sites)
        else:
            opportunities(db,uid,sites,api.listings(db,uid))
    except (ValueError, PermissionError) as error:
        st.error(str(error))

