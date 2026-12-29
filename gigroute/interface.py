"""Shared branding and public workspace selection."""
import base64
import re
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent
ROLES = {
    "admin": ("Admin", "Review registrations, verify documents and monitor marketplace activity.",
              "Admin sign in", "M12 2 3 6v5c0 5 4 9 9 11 5-2 9-6 9-11V6Z M8 12l3 3 5-6"),
    "partner": ("Partner", "Compare predicted take-home pay, explore pickup routes and apply for shifts.",
                "Join as partner", "M9 17a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0 M22 17a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0 M5.5 17 10 9h6l-4 8H5.5M18.5 17 15 5h-3M10 9 8 6H5M10 9l2 8"),
    "company": ("Company", "Forecast partner availability, find staffing gaps and post shifts for your business.",
                "Register a business", "M3 21h18M5 21V3h10v18M15 9h5v12M8 7h1m2 0h1M8 11h1m2 0h1M8 15h1m2 0h1M9 21v-3h2v3"),
}


def artwork(markup):
    """Embed local SVGs as images so Streamlit preserves their paths and gradients."""
    def replace(match):
        svg = match.group()
        if "xmlns=" not in svg:
            svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ')
        modes = ("trip", "supply") if "gr-road" in svg else ("icon",)
        images = []
        for mode in modes:
            hidden = "supply" if mode == "trip" else "trip"
            styled = svg.replace("</svg>", f"<style>.{hidden}{{display:none}}</style></svg>")
            data = base64.b64encode(styled.encode()).decode()
            images.append(f'<img alt="" class="{mode}" src="data:image/svg+xml;base64,{data}">')
        return "".join(images)

    return re.sub(r"<svg\b.*?</svg>", replace, markup, flags=re.S)



def header():
    st.html(ROOT / "interface.css")
    st.html(artwork("""
    <div class="gr-head">
      <div><svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
        <rect width="40" height="40" rx="12" fill="#ff7226"/>
        <path d="M10 29 20 11H31L21 29H10M17 20H31" stroke="#120c10" stroke-width="3.5" fill="none"/>
        <circle cx="10" cy="29" r="3.5" fill="white"/><circle cx="31" cy="11" r="3.5" fill="white"/>
      </svg>Gig<span>Route</span></div>
      <small>Pune &nbsp; / &nbsp; Simulation</small>
    </div>"""))


def landing(sign_in):
    st.html(artwork((ROOT / "preview.html").read_text(encoding="utf8")), unsafe_allow_javascript=True)
    heading, login = st.columns([2, 1])
    heading.html('<div class="gr-choose">Choose your workspace</div>')
    if login.button("Sign in to existing account", icon=":material/login:", width="stretch"):
        access("returning", sign_in)
    for col, (role, (title, summary, action, path)) in zip(st.columns(3), ROLES.items()):
        with col, st.container(key="entry_" + role, border=True):
            st.html(artwork(f"""
            <div class="gr-card">
              <div><svg width="25" height="25" viewBox="0 0 24 24" fill="none" stroke="{dict(admin='#c49bff', partner='#ff822e', company='#ffa967')[role]}"
                stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                <path d="{path}"/></svg></div>
              <strong>{title}</strong>
            </div><div class="gr-copy">{summary}</div>"""))
            if st.button(action, icon=":material/arrow_forward:", icon_position="right",
                         width="stretch", type="primary" if role == "partner" else "secondary"):
                access(role, sign_in)
    with st.expander("Already have a password account?"):
        sign_in()


@st.dialog("Account access")
def access(role, sign_in):
    if role == "admin":
        st.subheader("Administrator sign in")
        st.caption("Use your administrator credentials to review applications.")
        sign_in(admin_only=True)
        return
    partner = role == "partner"
    if role == "returning":
        st.subheader("Welcome back")
        st.write("Use the same Google account you registered with to open your dashboard or check your application.")
        if (ROOT.parent / ".streamlit/secrets.toml").is_file() and "auth" in st.secrets:
            if st.button("Sign in with Google", type="primary", width="stretch"):
                st.login()
        else:
            st.info("Google sign-in is awaiting configuration.")
        with st.expander("Use an existing password"):
            sign_in(key="returning")
        return
    st.subheader("Delivery partner" if partner else "Company or local shop")
    st.write("Have your vehicle photo and age ready. Motor vehicles also require a licence and registration number."
             if partner else "Have your GSTIN and business address ready.")
    st.caption("Sign in with a verified Gmail account. New registrations require a location and admin approval.")
    # Only a form preference survives the OAuth redirect. The server checks all roles.
    st.html(f"""<script>document.cookie = 'gr_form={role}; Path=/; SameSite=Lax; Max-Age=600';</script>""",
            unsafe_allow_javascript=True)
    if (ROOT.parent / ".streamlit/secrets.toml").is_file() and "auth" in st.secrets:
        if st.button("Continue with Google", type="primary", width="stretch"):
            st.login()
    else:
        st.info("Google sign-in is awaiting configuration. See Google sign-in in the README.")
    with st.expander("Use an existing password"):
        sign_in(key=role)

