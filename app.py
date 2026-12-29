"""Run streamlit run app.py from the project root."""
from contextlib import closing

import streamlit as st

from gigroute import auth, database, interface, verification
from gigroute.config import AREA_CENTERS, SHIFT_HOURS


def sign_in(key="login", admin_only=False):
    with st.form("admin_login" if admin_only else key, clear_on_submit=True):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password", max_chars=128)
        submitted = st.form_submit_button("Sign in", type="primary")
    if submitted:
        # A dialog submission can run on a different thread from the page.
        with closing(database.connect()) as db:
            user_id = auth.login(db, email, password)
            if admin_only and user_id is not None:
                account = auth.account(db, user_id)
                if not account or account["role"] != "admin":
                    user_id = None
        if user_id is None:
            st.error("Sign-in failed. Check your details or try again in five minutes.")
        else:
            st.session_state["user_id"] = user_id
            st.rerun()


def signup(db, claims):
    from gigroute.maps import gps

    st.subheader("Apply for an account")
    st.text(claims["email"])
    role = st.radio("Account type", ["Partner", "Company or local shop"], horizontal=True,
                    index=int(st.context.cookies.get("gr_form") == "company"))
    role = "partner" if role == "Partner" else "company"
    fields = {}
    if role == "partner":
        fields["vehicle_type"] = st.selectbox("Vehicle", auth.VEHICLES)
    st.caption("Capture your home or business location. Your address, GPS and uploads are saved for admin review. Use sample documents for this demo.")
    reading = getattr(gps(key="registration_gps", on_reading_change=lambda: None), "reading", None)
    if isinstance(reading, list) and len(reading) == 2:
        st.text(f"Location captured · {reading[0]}, {reading[1]}")
    elif reading is not None:
        st.warning("Allow location in your browser and retry on localhost or HTTPS.")
    feedback = st.empty()
    with st.form("register_" + role):
        name = st.text_input("Display name" if role == "partner" else "Business name", max_chars=80)
        address = st.text_input("Home address" if role == "partner" else "Business address", max_chars=300)
        if role == "company":
            fields["gstin"] = st.text_input("GSTIN", max_chars=15)
            fields["company_type"] = st.selectbox("Category", auth.TYPES)
        else:
            left, right = st.columns(2)
            fields["home_area"] = left.selectbox("Home area", list(AREA_CENTERS))
            fields["preferred_working_area"] = right.selectbox("Preferred area", list(AREA_CENTERS))
            fields["preferred_shift"] = left.selectbox("Preferred shift", list(SHIFT_HOURS))
            if fields["vehicle_type"] != "Bicycle":
                fields["licence_number"] = st.text_input("Driving licence number", max_chars=32)
                doc = st.file_uploader("Driving licence", type=["jpg","jpeg","png","pdf"], max_upload_size=5)
                fields["licence"] = doc.getvalue() if doc else None
                fields["registration"] = st.text_input("Vehicle registration number", max_chars=24)
            fields["vehicle_age"] = st.number_input("Vehicle age in completed years", 0, value=None)
            photo = st.file_uploader("One vehicle photograph", type=["jpg","jpeg","png"], max_upload_size=5)
            fields["photo"] = photo.getvalue() if photo else None
            fields["minimum_expected_earnings"] = left.number_input("Minimum net per shift (₹)", 1, value=500)
            fields["maximum_travel_distance_km"] = right.number_input("Travel limit (km)", 0.1, value=8.0)
            fields["fuel_cost_per_km"] = st.number_input("Fuel or charging cost (₹/km, zero for bicycles)", 0.0)
            st.caption("You start unavailable with location sharing off.")
        submitted = st.form_submit_button("Submit for admin review", type="primary")
    if submitted:
        try:
            verification.submit(db, claims, role, name, address, reading, **fields)
        except ValueError as error:
            feedback.error(f"Registration not submitted. {error}")
            st.error(f"Registration not submitted. {error}")
        else:
            st.rerun()


def sign_out():
    if st.button("Sign out"):
        st.session_state.clear()
        if st.user.get("is_logged_in"):
            st.logout()
        st.rerun()


def private_view(db, user):
    uid, role = user["user_id"], user["role"]
    sign_out()
    if user["registration_status"] not in (None, "Approved"):
        if user["registration_status"] == "Pending":
            st.subheader("Application received")
            st.success("Your registration is saved. An administrator will review it before your dashboard opens.")
        st.text(user["company_name"] or user["partner_name"])
        st.info("Registration status · " + user["registration_status"])
        st.button("Refresh status")
        return
    owner = auth.require_role(db, uid, role)
    if role == "admin":
        from gigroute.admin_ui import dashboard
        dashboard(db, uid)
    elif role == "partner":
        from gigroute.partner_ui import dashboard
        dashboard(db, uid)
    else:
        from gigroute.company_ui import dashboard
        dashboard(db, uid)


def main():
    st.set_page_config(page_title="GigRoute | Pune", page_icon="🛵", layout="wide")
    interface.header()
    database.initialize()
    with closing(database.connect()) as db:
        if st.user.get("is_logged_in"):
            claims = st.user.to_dict()
            try:
                subject, email = verification.identity(claims)
            except ValueError as error:
                st.warning(str(error))
                if st.button("Sign in again with Google", type="primary"):
                    st.session_state.clear()
                    st.login()
                    return
                sign_out()
                return
            row = db.execute("SELECT user_id FROM verification WHERE google_id=?", (subject,)).fetchone()
            if not row:
                sign_out()
                if db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
                    st.warning("This email already has an account. Sign out and use the existing login.")
                else:
                    signup(db, claims)
                return
            user = auth.account(db, row["user_id"])
            if not user:
                st.warning("Account suspended.")
                sign_out()
                return
        else:
            user = auth.account(db, st.session_state.get("user_id"))
        if user:
            private_view(db, user)
            return
        st.session_state.pop("user_id", None)
        interface.landing(sign_in)


if __name__ == "__main__":
    main()

