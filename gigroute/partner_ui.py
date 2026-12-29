"""Partner dashboard. Only the fitted model is cached across users."""
import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

from . import partner as api, planner, roads
from .config import OPEN_END
from .auth import VEHICLES
from .config import AREA_CENTERS, DEMO_DATE, SHIFT_HOURS
from .earnings_prediction import estimate
from .intelligence import PAY
from .recommendation import WEIGHTS, origin


@st.cache_resource
def earnings_model():
    return joblib.load(PAY)


def save(message, action, *args, **kwargs):
    action(*args, **kwargs)
    st.session_state["partner_message"] = message
    st.rerun()


def choice(panel, label, options, value):
    return panel.selectbox(label, list(options), index=list(options).index(value))


def daily_totals(logs, apps, rate, model):
    """Count each accepted shift once, replacing its estimate when reported."""
    reported = logs.groupby("earning_date").total_net_earnings.sum().rename("Reported")
    remaining = pd.DataFrame([a for a in apps if a["status"] == "Accepted" and not a["earning_record_id"]])
    if remaining.empty:
        return reported.to_frame()
    amounts = estimate(remaining, rate, model).estimated_take_home
    days = pd.to_datetime(remaining.start_datetime).dt.strftime("%Y-%m-%d")
    forecast = amounts.groupby(days).sum().rename("Expected")
    return pd.concat([reported, forecast], axis=1).sort_index().dropna(axis=1, how="all")


def daily_chart(logs, apps, p):
    if logs.empty and not any(a["status"] == "Accepted" for a in apps):
        st.caption("Daily earnings appear once a shift is accepted. Preview pay in Marketplace before applying.")
        return
    daily = daily_totals(logs, apps, p["fuel_cost_per_km"], earnings_model())
    st.markdown("#### Daily take-home")
    fig = px.bar(daily, x=daily.index, y=list(daily.columns), barmode="group",
                 color_discrete_map={"Reported": "#ff822e", "Expected": "#bb93ff"},
                 labels={"value": "Take-home (₹)", "variable": "Source"})
    fig.update_xaxes(type="category", title=None)
    fig.update_layout(height=300, legend=dict(orientation="h", y=1.18), margin=dict(t=30,b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("Orange shows self-reported pay. Violet estimates accepted shifts still awaiting a report "
               "using your current fuel rate. Estimates include fixed pay and exclude commuting.")


def pay_range(row, target):
    st.write(f"Estimated range **₹{row.pay_low:,.0f} to ₹{row.pay_high:,.0f}** · Target ₹{target:,.0f}")
    if row.downside:
        st.warning("There is a risk of losing money on this shift. Check your costs before committing.")
    elif row.pay_low < target <= row.estimated_take_home:
        st.caption("The estimate clears your target, but a lower-paying shift could fall short.")
    if row.limited_history:
        st.caption("Limited history for this company or these terms. Treat the estimate cautiously.")
    st.caption("This range covered about 80% of simulated test shifts overall. Individual results can fall outside it.")


def shift_chart(matches, oid, chosen, target):
    ids = list(dict.fromkeys([oid, *chosen]))
    if len(ids) == 1:
        ids.extend(i for i in matches.index[:3] if i != oid)
    rows = matches.loc[ids].copy()
    rows["Shift"] = [f"#{int(r['rank'])} · {r.area} · {r['shift']}" for _, r in rows.iterrows()]
    rows["Status"] = ["Selected" if i == oid else "Alternative" for i in ids]
    rows["lower_error"] = rows.estimated_take_home - rows.pay_low
    rows["upper_error"] = rows.pay_high - rows.estimated_take_home
    fig = px.bar(rows, x="estimated_take_home", y="Shift", orientation="h", color="Status",
                 error_x="upper_error", error_x_minus="lower_error",
                 color_discrete_map={"Selected": "#ff822e", "Alternative": "#b58aff"},
                 text_auto=".2f", hover_data=["company_name","start_datetime","distance_km"],
                 labels={"estimated_take_home": "Expected take-home (₹)"})
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_traces(error_x_color="#f4e7ff", error_x_thickness=1.5)
    fig.update_xaxes(range=[min(0, rows.pay_low.min()*1.1), max(target, rows.pay_high.max())*1.12])
    fig.add_vline(x=target, line_dash="dot", line_color="#faf8ff", annotation_text=f"Target ₹{target:g}")
    fig.update_layout(height=155+45*len(rows), showlegend=False, margin=dict(t=32,b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("Orange marks your selection. Violet shows alternatives. Thin lines show historical error ranges. Estimates include fixed pay and exclude commuting.")


def overview(db, uid, p):
    apps = api.applications(db, uid)
    logs = api.earnings(db, uid)
    stats = [("Availability","Available" if p["available_now"] else "Off"),
             ("Pending",sum(a["status"]=="Pending" for a in apps)),
             ("Accepted",sum(a["status"]=="Accepted" for a in apps)),
             ("Reported take-home",f"₹{logs.total_net_earnings.sum():,.2f}")]
    for col, (name, value) in zip(st.columns(4),stats):
        col.metric(name, value, border=True)
    daily_chart(logs, apps, p)
    if not logs.empty or p["available_now"]:
        from .insights import partner_summary
        partner_summary(db, uid, p, logs, earnings_model(), pay_range)
    st.markdown("#### Your shift preferences")
    st.write(f"{p['preferred_working_area']} · {p['preferred_shift']} · up to {p['maximum_travel_distance_km']:g} km "
             f"· ₹{p['minimum_expected_earnings']:g} minimum net per shift")
    if not p["available_now"]:
        st.info("Turn on availability to see personalized matches and apply. You can still browse the marketplace.")
    if apps:
        st.markdown("#### Recent applications")
        st.dataframe(pd.DataFrame(apps)[["company_name","area","start_datetime","status"]].head(5),
                     hide_index=True, width="stretch")


def edit_profile(db, uid, p):
    with st.form("preferences"):
        name = st.text_input("Display name",p["partner_name"],max_chars=80)
        a,b = st.columns(2)
        home = choice(a,"Home area",AREA_CENTERS,p["home_area"])
        area = choice(b,"Preferred area",AREA_CENTERS,p["preferred_working_area"])
        shift = choice(a,"Preferred shift",SHIFT_HOURS,p["preferred_shift"])
        vehicle = choice(b,"Vehicle",VEHICLES,p["vehicle_type"])
        months = a.number_input("Experience (months)",0,value=p["experience_months"])
        rate = b.number_input("Fuel or charging cost (₹/km)",0.,value=p["fuel_cost_per_km"])
        minimum = a.number_input("Minimum net per shift (₹)",.01,value=p["minimum_expected_earnings"])
        limit = b.number_input("Maximum travel distance (km)",.01,value=p["maximum_travel_distance_km"])
        st.caption("Set bicycle costs to zero. Saving preferences recalculates your next marketplace results.")
        if st.form_submit_button("Save profile",type="primary"):
            save("Profile saved.",api.update_profile,db,uid,name,home,area,shift,vehicle,months,minimum,limit,rate)


def availability(db, uid, p):
    active = st.toggle("Available for opportunities",value=p["available_now"])
    consent = st.checkbox("Allow GigRoute to store and use a shared location",value=p["location_consent"])
    st.caption("With sharing off, saved coordinates are deleted when you save. Your home area center is used "
               "for approximate distances and aggregate workforce counts. Change it in Profile.")
    point = None
    if consent and st.checkbox("Enter a simulated Pune location"):
        lat, lon = origin(p)[0]
        a,b = st.columns(2)
        point = (a.number_input("Latitude",value=lat,format="%.6f",step=.0001),
                 b.number_input("Longitude",value=lon,format="%.6f",step=.0001))
    st.write("Saved distance reference · " + origin(p)[1])
    if st.button("Save availability",type="primary"):
        save("Availability saved.",api.availability,db,uid,active,consent,point)


def marketplace(db, uid, p):
    mapped = st.session_state.pop("map_shift", None)
    listings, ranked = api.marketplace(db,uid,earnings_model() if p["available_now"] else None)
    if listings.empty:
        st.info("No new published listings fit your application history and accepted schedule.")
        return
    st.caption(f"{len(listings)} new listings · {len(ranked)} within your active preferences · "
               f"Simulation from {DEMO_DATE:%d %b %Y}, Pune time")
    a,b,c = st.columns(3)
    filters = [(a,"Company","company_name"),(b,"Area","area"),(c,"Shift","shift")]
    for panel, label, field in filters:
        selected = panel.selectbox(label,["All",*sorted(listings[field].unique())])
        if selected != "All":
            listings = listings.loc[listings[field].eq(selected)]
            ranked = ranked.loc[ranked[field].eq(selected)]
    if st.checkbox("Only companies with a linked reviewer account"):
        listings = listings.loc[listings.linked_account]
        ranked = ranked.loc[ranked.linked_account]
    with st.expander("Browse published listings",expanded=ranked.empty):
        st.dataframe(listings[["company_name","linked_account","warehouse_name","area","start_datetime","end_datetime",
                               "payment_per_delivery","shift_payment","incentive_amount",
                               "incentive_threshold_orders","available_vacancies","opportunity_id"]],
                     hide_index=True,width="stretch")
    if not p["available_now"]:
        st.info("Save your availability to unlock personalized recommendations and applications.")
        return
    if st.checkbox("Only show estimates meeting my minimum"):
        ranked = ranked.loc[ranked.meets_minimum]
    if ranked.empty:
        st.info("No matches. Check marketplace filters and your travel limit in Profile.")
        return
    st.markdown("#### Recommended shifts")
    st.caption(f"{ranked.iloc[0].distance_source} · straight-line distance · target ₹{p['minimum_expected_earnings']:g}. "
               "Simulated take-home excludes commuting. Average absolute error was ₹110.99 on simulated test shifts.")
    st.dataframe(ranked[["rank","company_name","linked_account","area","start_datetime","shift","distance_km",
                         "estimated_take_home","meets_minimum","score","opportunity_id"]].round(2),
                 hide_index=True,width="stretch")
    matches = ranked.set_index("opportunity_id")
    ids = list(matches.index)
    def label_for(oid):
        r = matches.loc[oid]
        return f"{r.company_name} · {r.area} · {r.start_datetime} · {oid}"
    chosen = st.multiselect("Compare up to three shifts",ids,default=ids[:2],max_selections=3,
                            format_func=label_for)
    if chosen:
        comparison = matches.loc[chosen].copy()
        comparison["estimated_delivery_fuel"] = (comparison.shift_hours * comparison.estimated_orders_per_hour
            * comparison.average_delivery_distance_km * p["fuel_cost_per_km"]).round(2)
        fields = {"company_name":"Company","warehouse_name":"Pickup","start_datetime":"Start",
                  "end_datetime":"End","distance_km":"Straight-line km","available_vacancies":"Open positions",
                  "payment_per_delivery":"Per delivery (₹)","incentive_amount":"Conditional bonus (₹)",
                  "incentive_threshold_orders":"Orders for bonus","estimated_delivery_fuel":"Illustrative fuel (₹)",
                  "predicted_net":"Predicted net before fixed pay (₹)","shift_payment":"Fixed pay (₹)",
                  "estimated_take_home":"Estimated take-home (₹)","score":"Suitability / 100"}
        st.table(comparison[list(fields)].round(2).rename(columns=fields).astype(str).T)
        st.caption("Illustrative fuel = forecast orders × hours × km per delivery × your rate. "
                   "The net prediction already accounts for expenses. Do not deduct this estimate again.")
    if mapped and mapped not in ids:
        st.warning("The previewed shift is unavailable with your saved profile. Review another shift below.")
    if mapped in ids:
        st.session_state["review_offer"] = mapped
    oid = st.selectbox("Opportunity to review", ids, format_func=label_for, key="review_offer")
    row = matches.loc[oid]
    with st.container(border=True):
        st.markdown("#### Before you apply")
        a, b, c = st.columns(3)
        a.metric("Expected take-home", f"₹{row.estimated_take_home:,.2f}")
        b.metric("Expected per hour", f"₹{row.estimated_take_home / row.shift_hours:,.2f}")
        c.metric("Pickup distance", f"{row.distance_km:.2f} km")
        pay_range(row, p["minimum_expected_earnings"])
        shift_chart(matches, oid, chosen, p["minimum_expected_earnings"])
        st.text(row.explanation)
        if not row.linked_account:
            st.warning("Seeded company without a reviewer account. Applications here will remain pending unless withdrawn.")
        st.caption("Score contributions · " + " · ".join(
            f"{key.split('_')[0].title()} {row[key]*weight:.2f}" for key,weight in WEIGHTS.items()))
        st.caption("Review eligibility and existing work commitments. Applying does not reserve a position.")
        if st.button("Apply for this shift", type="primary", key=f"apply_{oid}"):
            save("Application submitted. Track it in Applications.",api.apply,db,uid,oid,earnings_model())


def applications(db, uid):
    apps = api.applications(db,uid)
    if not apps:
        st.info("No applications yet. Choose a shift in Marketplace.")
        return
    st.dataframe(pd.DataFrame(apps)[["status","company_name","warehouse_name","start_datetime","end_datetime",
                                    "payment_per_delivery","shift_payment","opportunity_id"]],
                 hide_index=True,width="stretch")
    st.button("Refresh decisions")
    pending = {a["application_id"]:a for a in apps if a["status"]=="Pending"}
    if pending:
        aid = st.selectbox("Pending application",list(pending),format_func=lambda i:
            f"{pending[i]['company_name']} · {pending[i]['start_datetime']} · #{i}")
        if st.checkbox("I understand this application cannot be resubmitted",key=f"withdraw_{aid}"):
            if st.button("Withdraw application"):
                save("Application withdrawn.",api.withdraw,db,uid,aid)
    if any(a["status"]=="Accepted" for a in apps):
        st.caption("Use Earnings to report a completed simulated shift.")


def earnings(db, uid, p):
    apps = api.applications(db, uid)
    logs = api.earnings(db, uid)
    daily_chart(logs, apps, p)
    accepted = {a["application_id"]:a for a in apps
                if a["status"]=="Accepted" and not a["earning_record_id"]}
    st.caption("Simulated self-reports only. These amounts are not company-verified payments.")
    if accepted:
        aid = st.selectbox("Accepted shift",list(accepted),format_func=lambda i:
            f"{accepted[i]['company_name']} · {accepted[i]['start_datetime']} · #{i}")
        item = accepted[aid]
        st.write(f"₹{item['payment_per_delivery']:g} per delivery · ₹{item['shift_payment']:g} fixed · "
                 f"₹{item['incentive_amount']:g} offered at {item['incentive_threshold_orders']} orders")
        with st.form(f"report_{aid}"):
            a,b = st.columns(2)
            deliveries = a.number_input("Completed deliveries",0)
            distance = b.number_input("Delivery distance (km)",0.)
            bonus = a.number_input("Incentive earned (₹)",0.)
            fuel = b.number_input("Reported fuel or charging expense (₹)",0.)
            other = a.number_input("Other expenses (₹)",0.)
            st.caption("Take-home = deliveries × rate + earned incentive + fixed pay − fuel − other expenses. "
                       "One report per accepted shift, dated to its scheduled day.")
            done = st.checkbox("I completed this shift in the simulation")
            if st.form_submit_button("Record earnings",type="primary"):
                save("Self-report recorded.",api.log_shift,db,uid,aid,deliveries,distance,bonus,fuel,other,completed=done)
    else:
        st.info("No accepted shifts awaiting a report.")
    if logs.empty:
        return
    st.markdown("#### Self-reported earnings")
    values = [("Reported shifts",len(logs)),("Take-home",f"₹{logs.total_net_earnings.sum():,.2f}"),
              ("Mean per shift",f"₹{logs.total_net_earnings.mean():,.2f}"),
              ("Operating expenses",f"₹{(logs.fuel_expense+logs.other_expenses).sum():,.2f}")]
    for col,(label,value) in zip(st.columns(4),values):
        col.metric(label,value,border=True)
    st.dataframe(logs,hide_index=True,width="stretch")


def road_options(db, uid, p, rows, accepted):
    start, source = origin(p)
    warehouses = {r["opportunity_id"]: r["warehouse_id"] for r in [*accepted, *rows]}
    coords = {wid: (lat, lon) for wid, lat, lon in db.execute(
        "SELECT warehouse_id, latitude, longitude FROM warehouses")}
    sites = {oid: coords[wid] for oid, wid in warehouses.items()}
    points = tuple(dict.fromkeys([start, *sites.values()]))
    st.caption(f"Starting from {source}. Compare sends this start and {len(set(sites.values()))} "
               "pickup locations to public OSRM for driving estimates. No live traffic or return trip. "
               "Each shift is assumed to finish at its warehouse.")
    key = (uid, points)
    if st.button("Compare road routes"):
        result = roads.matrix(points) if len(points)>1 else {(start,start): roads.Leg(0,0)}
        st.session_state["daily_roads"] = key, result
    saved, routes = st.session_state.get("daily_roads", (None, None))
    if saved != key:
        return None
    if not routes:
        st.warning("Road estimates unavailable. Showing the shift-only plan.")
        return None
    if st.button("Use shift-only plan"):
        del st.session_state["daily_roads"]
        return None
    if len(routes) < len(points)**2:
        st.warning("Some road connections are unavailable. Plans requiring those connections are excluded.")
    rate = p["fuel_cost_per_km"]
    comparison = []
    for r in rows:
        s = planner.shift(r)
        leg = routes.get((start, sites[s.oid]))
        if leg:
            net = (s.pay-leg.cost(rate))/100
            comparison.append({"Company": s.company, "Pickup": s.site, "Shift": r["shift"],
                               "Road km": leg.km, "Minutes": leg.minutes, "Travel ₹": leg.cost(rate)/100,
                               "Net ₹": net, "₹/hour": net*60/(s.minutes+leg.minutes)})
    if comparison:
        with st.expander("Compare individual shifts from your starting point"):
            st.dataframe(pd.DataFrame(comparison).sort_values("₹/hour", ascending=False).round(2),
                         hide_index=True, width="stretch")
    return routes, sites, start, rate


def daily_plan(db, uid, p):
    st.subheader("Daily earnings optimiser")
    a, b, c = st.columns(3)
    day = a.date_input("Demo work day", DEMO_DATE, min_value=DEMO_DATE, max_value=OPEN_END)
    target = b.number_input("Daily take-home target (₹)", 1, value=1000)
    hours = c.slider("Maximum working hours", 1, 24, 12)
    def clock_label(hour):
        suffix = "AM" if hour % 24 < 12 else "PM"
        return f"{hour % 12 or 12}:00 {suffix}" + (" (end of day)" if hour == 24 else "")

    left, right = st.columns(2)
    start = left.selectbox("Start time", range(24), index=6, format_func=clock_label)
    end = right.selectbox("End time", range(1, 25), index=23, format_func=clock_label)
    if end <= start:
        st.warning("Choose an end time after your start time on the same day.")
        return
    gap = st.slider("Minimum break between shifts (minutes)", 0, 180, 30, 15)
    st.caption("Breaks do not count as work. A positive break rules out adjacent shifts. "
               "We minimise work time to reach your target, then favour higher pay.")
    if not day:
        return
    model = earnings_model()
    accepted = [r for r in api.applications(db, uid) if r["status"] == "Accepted"
                and r["start_datetime"][:10] == day.isoformat()]
    fixed = []
    if accepted:
        logs = api.earnings(db, uid).set_index("opportunity_id").total_net_earnings
        remaining = [r for r in accepted if r["opportunity_id"] not in logs]
        for r in accepted:
            if r["opportunity_id"] in logs:
                fixed.append(planner.shift(dict(r, estimated_take_home=logs[r["opportunity_id"]]), "Reported"))
        if remaining:
            values = estimate(pd.DataFrame(remaining), p["fuel_cost_per_km"], model)
            for r, pay in zip(remaining, values.estimated_take_home):
                fixed.append(planner.shift(dict(r, estimated_take_home=pay), "Accepted"))

    _, ranked = api.marketplace(db, uid, model)
    rows = ranked.loc[pd.to_datetime(ranked.start_datetime).dt.date == day]
    if not p["available_now"]:
        st.info("Turn on Availability to include new shifts.")
    records = rows.to_dict("records")
    offers = [planner.shift(r) for r in records]
    routing = road_options(db, uid, p, records, accepted) if offers or fixed else None
    if offers:
        labels = {s.oid: f"{s.company} · {s.site} · {s.start//60:02}:00 · {s.oid}" for s in offers}
        excluded = st.multiselect("Exclude shifts to explore alternatives", list(labels),
                                  format_func=labels.get)
        offers = [s for s in offers if s.oid not in excluded]
    args = fixed, offers, target*100, hours*60, start*60, end*60, gap
    legs = []
    if routing:
        plan, legs, warning = roads.choose(*args, *routing)
        st.caption("Road mode minimises time from departure to final shift end, including breaks. "
                   "Your working window and hour cap apply to shifts only.")
    else:
        plan, warning = planner.optimise(*args)
    if warning:
        st.warning(warning)
    cost = sum(leg.cost(p["fuel_cost_per_km"]) for leg in legs)
    total = (sum(s.pay for s in plan)-cost)/100
    a, b, c = st.columns(3)
    a.metric("Projected take-home", f"₹{total:,.2f}")
    b.metric("Work hours", f"{sum(s.minutes for s in plan)/60:g}")
    c.metric("Still needed", f"₹{max(0, target-total):,.2f}")
    if legs:
        elapsed = plan[-1].end-plan[0].start+legs[0].minutes
        a, b, c = st.columns(3)
        a.metric("Road travel", f"{sum(x.km for x in legs):.1f} km", f"{sum(x.minutes for x in legs)} min", delta_color="off")
        b.metric("Travel cost deducted", f"₹{cost/100:,.2f}")
        c.metric("Effective ₹/hour", f"₹{total*60/elapsed:,.2f}")
    elif not routing:
        st.caption("Shift-only plan excludes commuting time and costs.")
    st.caption("Simulated estimates include fixed pay. Reported pay replaces estimates. "
               "Only accepted work is reserved. Pending applications are excluded.")
    if not plan:
        st.info("No eligible work fits. Try another day or adjust your limits.")
    elif total < target and not warning:
        st.info("Target out of reach with these settings. Showing the highest projected take-home.")
    for i, s in enumerate(plan):
        travel = legs[i].minutes if legs else 0
        if i and s.start > plan[i-1].end + travel:
            st.caption(f"Break · {s.start-plan[i-1].end-travel} minutes")
        if legs:
            departure = s.start-travel
            st.caption(f"Leave at {departure//60:02}:{departure%60:02} · {legs[i].km:.2f} km "
                       f"· {travel} min · ₹{legs[i].cost(p['fuel_cost_per_km'])/100:.2f}")
        with st.container(border=True):
            st.write(f"**{s.start//60:02}:{s.start%60:02} – {s.end//60:02}:{s.end%60:02}** "
                     f"· {s.status} · ₹{s.pay/100:,.2f}")
            st.text(f"{s.company} · {s.site}")
            if s.status == "Suggested" and st.button("Apply for shift", key=f"plan_{s.oid}"):
                save("Application pending. Plan recalculated without pending shifts.", api.apply, db, uid, s.oid,model)


@st.fragment(run_every="10s")
def delivery_notifications(uid):
    from contextlib import closing
    from . import database
    with closing(database.connect()) as db:
        for a in api.applications(db, uid):
            if a["status"] != "Accepted" or a["earning_record_id"]:
                continue
            aid = a["application_id"]
            with st.container(border=True):
                if not a["started_at"]:
                    st.success(f"{a['company_name']} accepted your application.")
                else:
                    st.info(f"Delivery in progress · {a['company_name']}")
                st.text(f"{a['warehouse_name']} · {a['area']} · {a['start_datetime']}")
                if not a["started_at"]:
                    if st.button("Start delivery", key=f"start_{aid}", type="primary"):
                        save("Delivery started.", api.start_delivery, db, uid, aid)
                else:
                    lat, lon = db.execute("SELECT latitude,longitude FROM warehouses WHERE warehouse_id=?",
                                          (a["warehouse_id"],)).fetchone()
                    st.link_button("Pickup directions", f"https://www.google.com/maps/dir/?api=1&destination={lat},{lon}")
                    st.caption("When finished, record this shift in Earnings.")


def dashboard(db, uid):
    p = api.profile(db,uid)
    st.subheader("Partner account")
    st.text(p["partner_name"])
    delivery_notifications(uid)
    page = st.radio("Workspace",["Overview","Daily plan","Trip map","Profile","Availability","Marketplace","Applications","Earnings"],
                    key="partner_nav", horizontal=True)
    if "partner_message" in st.session_state:
        st.success(st.session_state.pop("partner_message"))
    try:
        if page=="Trip map":
            from .maps import trip
            trip(db,uid,p,earnings_model)
        elif page=="Applications":
            applications(db,uid)
        else:
            views = {"Overview":overview,"Profile":edit_profile,"Availability":availability,
                     "Marketplace":marketplace,"Earnings":earnings,"Daily plan":daily_plan}
            views[page](db,uid,p)
    except (ValueError, PermissionError) as error:
        st.error(str(error))

