import streamlit as st

from . import admin, auth


def registrations(db, uid):
    from . import verification

    auth.require_role(db, uid, "admin")
    st.subheader("Registration review")
    pending = db.execute("""SELECT u.user_id, u.email, c.company_id, c.company_name,
        c.company_type, p.partner_name, p.vehicle_type FROM users u
        LEFT JOIN companies c USING(user_id)
        LEFT JOIN partners p USING(user_id)
        LEFT JOIN verification v ON v.user_id=u.user_id
        WHERE c.registration_status='Pending' OR v.partner_status='Pending'
        ORDER BY u.user_id""").fetchall()
    if not pending:
        st.info("No pending registrations.")
    for row in pending:
        applicant = row["user_id"]
        cid = row["company_id"]
        with st.container(border=True):
            st.text(row["company_name"] or row["partner_name"])
            st.text(f"{row['email']} · {row['company_type'] or row['vehicle_type']}")
            v = db.execute("SELECT * FROM verification WHERE user_id=?", (applicant,)).fetchone()
            if v:
                st.text(f"{v['address']} · GPS {v['latitude']}, {v['longitude']}")
                if cid:
                    st.text("GSTIN " + v["gstin"])
                else:
                    st.text(f"Vehicle age · {v['vehicle_age']} years")
                    if v["licence"]:
                        st.text(f"Licence {v['licence_number']} · Registration {v['registration']}")
                        if v["licence"].startswith(b"%PDF-"):
                            st.download_button("View licence PDF", v["licence"], "licence.pdf",
                                               "application/pdf", key=f"doc{applicant}")
                        else:
                            st.image(v["licence"], caption="Driving licence", width=320)
                    st.image(v["photo"], caption="Vehicle", width=320)
            else:
                st.caption("Existing application submitted before Google registration.")
            left, right = st.columns(2)
            for col, label, outcome in [(left,"Approve","Approved"), (right,"Reject","Rejected")]:
                if col.button(label, key=f"{label}{applicant}"):
                    try:
                        if cid:
                            auth.review_company(db, uid, cid, outcome)
                        else:
                            verification.review_partner(db, uid, applicant, outcome)
                    except ValueError as error:
                        st.warning(str(error))
                    else:
                        st.rerun()


def change(action, *args):
    try:
        action(*args)
    except ValueError as error:
        st.warning(str(error))
    else:
        st.session_state["admin_message"] = "Change saved."
        st.rerun()


def accounts(db, uid, rows, section):
    name = "company_name" if section == "Companies" else "partner_name"
    rows["access"] = rows.active.map({1:"Active", 0:"Suspended"}).fillna("Imported")
    st.caption("Imported profiles have no login. Suspension blocks access and hides offers or availability. "
               "Restoring access keeps prior registration decisions and commitments.")
    st.dataframe(rows.drop(columns=["active"]), hide_index=True)
    linked = rows.dropna(subset=["user_id"])
    if linked.empty:
        st.info("No registered accounts in this selection.")
        return
    labels = {int(r.user_id): f"{getattr(r,name)} · User {int(r.user_id)} · {r.access}"
              for r in linked.itertuples()}
    target = st.selectbox("Registered account", list(labels), format_func=labels.get, key=section)
    active = bool(linked.loc[linked.user_id == target, "active"].iloc[0])
    label = "Suspend" if active else "Restore"
    if st.button(f"{label} account", key=f"{label}_{target}"):
        change(admin.set_active, db, uid, target, not active)


def monitor(db, uid, rows, section):
    if rows.empty:
        st.info("No records yet.")
        return
    statuses = st.multiselect("Status", sorted(rows.status.unique()), key="status_"+section)
    if statuses:
        rows = rows[rows.status.isin(statuses)]
    search = st.text_input("Find by opportunity or company ID", key="find_"+section).strip()
    if search:
        rows = rows[(rows.opportunity_id == search) | (rows.company_id == search)]
    st.caption(f"{len(rows)} matching records")
    st.dataframe(rows, hide_index=True)
    if section == "Opportunities":
        eligible = rows[(rows.status == "Published") & (rows.opportunity_period == "Upcoming")]
        if not eligible.empty:
            oid = st.selectbox("Review published listing", eligible.opportunity_id.tolist())
            st.dataframe(eligible[eligible.opportunity_id == oid], hide_index=True)
            if st.checkbox("Close this listing permanently and reject pending applications. "
                           "Accepted applications remain unchanged.", key="confirm_"+oid):
                if st.button("Close listing", key="close_"+oid):
                    change(admin.moderate, db, uid, oid)


def dashboard(db, uid):
    counts = admin.overview(db, uid)
    st.subheader("Platform administration")
    for col, (label, value) in zip(st.columns(len(counts)), counts.items()):
        col.metric(label.title(), value)
    st.caption("Totals include imported profiles. Published counts upcoming listings by status, "
               "including those hidden by account suspension.")
    section = st.radio("Workspace", ["Registrations", "Demo companies", *admin.QUERIES, "Analytics", "Model performance"], horizontal=True)
    if "admin_message" in st.session_state:
        st.success(st.session_state.pop("admin_message"))
    if section == "Registrations":
        registrations(db, uid)
    elif section == "Demo companies":
        from .demo_ui import demo_access
        demo_access(db, uid, change)
    elif section == "Model performance":
        from .insights import monitoring
        monitoring(db, uid)
    elif section == "Analytics":
        offers = admin.records(db, uid, "Opportunities")
        apps = admin.records(db, uid, "Applications")
        st.markdown("#### Published vacancies by area")
        live = offers[(offers.status == "Published") & (offers.opportunity_period == "Upcoming")]
        if live.empty:
            st.info("No published vacancies.")
        else:
            st.bar_chart(live.groupby("area").available_vacancies.sum())
        st.markdown("#### Applications by decision")
        if apps.empty:
            st.info("No applications yet.")
        else:
            st.bar_chart(apps.status.value_counts())
    else:
        rows = admin.records(db, uid, section)
        if section in ("Companies","Partners"):
            accounts(db, uid, rows, section)
        else:
            monitor(db, uid, rows, section)
