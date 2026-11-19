import state  # noqa: F401  (sets sys.path)
import streamlit as st

from state import DISCLAIMER, current_profile, mode_label, sidebar

st.set_page_config(page_title="Diet Cart", page_icon="🥗", layout="wide")
sidebar()

st.title("🥗 Diet Cart")
st.write("A diet-aware shopping assistant: it reads your prescription, plans meals within your budget, "
         "writes the recipe, and fills your Instamart cart once you confirm.")
st.info(DISCLAIMER)

p = current_profile()
c1, c2, c3 = st.columns(3)
c1.metric("Profile", p.name if p else "—")
c2.metric("Rules from reports", len(p.constraints.hard) if p else 0)
c3.metric("Cart mode", mode_label())

st.subheader("Steps")
st.page_link("pages/1_Profile.py", label="1. Profile & prescription", icon="🧾")
st.page_link("pages/2_Plan.py", label="2. Meal plan", icon="📅")
st.page_link("pages/3_Cook_and_Cart.py", label="3. Cook & cart", icon="🛒")
st.page_link("pages/4_Progress.py", label="4. Progress & streak", icon="📈")
st.caption("This app never places orders or pays. You finish checkout in the Instamart app.")
