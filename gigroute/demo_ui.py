import streamlit as st

from . import company, company_ui, demo_companies as demo


def demo_access(db, uid, change):
    st.subheader("Demo companies")
    rows = {r["company_id"]: r for r in demo.choices(db, uid)}
    if len(rows) < 8 and st.button("Enable imported company accounts"):
        change(demo.provision, db, uid)
    if not rows:
        return
    names = {cid: f"{r['company_name']} · {r['pending']} pending" for cid, r in rows.items()}
    cid = st.selectbox("Demo company", list(names), format_func=names.get)
    row = rows[cid]
    if "company_message" in st.session_state:
        st.success(st.session_state.pop("company_message"))
    if row["active"]:
        st.markdown("#### Applications")
        workspace = demo.Workspace(uid, cid)
        company_ui.applications(db, workspace, company.applications(db, workspace))
    else:
        st.warning("Restore this account in Companies before reviewing applications.")

    st.markdown("#### Company access")
    st.text("Demo login · " + row["email"])
    st.caption("Password configured." if row["password_set"] else "Set a password to enable separate sign-in.")
    with st.expander("Set or reset demo password"):
        with st.form("password_" + cid, clear_on_submit=True):
            password = st.text_input("New password (15–128 characters)", type="password", max_chars=128)
            confirm = st.text_input("Repeat password", type="password", max_chars=128)
            if st.form_submit_button("Save demo password"):
                if password != confirm:
                    st.error("Passwords differ.")
                else:
                    change(demo.set_password, db, uid, cid, password)
        st.caption("Use the demo email and password under Already have a password account on the homepage.")

    options = demo.managers(db, uid)
    current = row["manager_id"]
    st.text("Linked account · " + (options.get(current, "Inactive account") if current else "None"))
    st.caption("Linking grants full management of this demo company alongside the existing business.")
    ids = [None, *options]
    target = st.selectbox("Approved company account", ids,
                          format_func=lambda i: options.get(i, "No linked account"),
                          index=ids.index(current) if current in options else 0,
                          key="manager_" + cid)
    if target != current:
        label = "Link account" if target else "Remove link"
        if st.button(label, key=f"link_{cid}_{target}"):
            change(demo.link, db, uid, cid, target)
