"""FinPilot Authentication & Session Management Module.

Provides simple demo authentication using Streamlit session state and
environment variables / secrets (DEMO_USERNAME, DEMO_PASSWORD).
"""

import os
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

def get_demo_credentials():
    """Retrieve demo credentials from Streamlit secrets, environment variables, or default."""
    username = None
    password = None

    # 1. Check Streamlit secrets first (Cloud deployment priority)
    try:
        if hasattr(st, "secrets"):
            if "DEMO_USERNAME" in st.secrets:
                username = str(st.secrets["DEMO_USERNAME"]).strip()
            if "DEMO_PASSWORD" in st.secrets:
                password = str(st.secrets["DEMO_PASSWORD"]).strip()
    except Exception:
        pass

    # 2. Check environment variables
    if not username:
        username = os.getenv("DEMO_USERNAME")
    if not password:
        password = os.getenv("DEMO_PASSWORD")

    # 3. Safe demo fallback
    username = username or "admin"
    password = password or "finpilot123"

    return username, password


def is_authenticated() -> bool:
    """Check if the current session is authenticated."""
    return st.session_state.get("authenticated", False)


def login(username: str, password: str) -> bool:
    """Validate credentials and update session state."""
    demo_user, demo_pass = get_demo_credentials()
    if username == demo_user and password == demo_pass:
        st.session_state["authenticated"] = True
        st.session_state["username"] = username
        return True
    return False


def logout():
    """Clear authentication state and reset session."""
    st.session_state["authenticated"] = False
    st.session_state.pop("username", None)
    st.rerun()


def render_login_form():
    """Display the login form in a centered container."""
    st.markdown(
        """
        <div style="text-align: center; margin-bottom: 2rem;">
            <h1>🧭 FinPilot</h1>
            <p style="color: #64748b; font-size: 1.1rem;">Personal Finance Decision Support Agent</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    demo_user, demo_pass = get_demo_credentials()

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.container(border=True):
            st.subheader("🔐 Demo Login")
            st.caption("Please log in with the hackathon demo credentials.")

            with st.form("login_form"):
                user_input = st.text_input("Username", value=demo_user)
                pass_input = st.text_input("Password", type="password", value=demo_pass)
                submit_button = st.form_submit_button("Log In", use_container_width=True)

                if submit_button:
                    if login(user_input, pass_input):
                        st.success("Login successful! Loading FinPilot...")
                        st.rerun()
                    else:
                        st.error("Invalid username or password. Please try again.")

            st.info(f"💡 **Demo Credentials:** `{demo_user}` / `{demo_pass}`")


def render_sidebar_auth():
    """Display logged in user info and logout button in the sidebar."""
    if is_authenticated():
        username = st.session_state.get("username", "admin")
        st.sidebar.markdown("---")
        st.sidebar.markdown(f"👤 **Logged in as:** `{username}`")
        if st.sidebar.button("🚪 Log Out", use_container_width=True):
            logout()


def require_login():
    """Enforce authentication on any Streamlit page.

    Halts page execution with st.stop() if not logged in.
    Renders sidebar session status if authenticated.
    """
    if not is_authenticated():
        render_login_form()
        st.stop()
    else:
        render_sidebar_auth()
