import sys  # noqa: E401
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # app/ (for `state`)
import state  # noqa: F401,E402

from datetime import date, timedelta  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core import store  # noqa: E402
from core.models import Checkin, WeightEntry  # noqa: E402
from core.progress import current_streak, upsert_checkin, upsert_weight  # noqa: E402
from state import current_profile, profile_name, sidebar  # noqa: E402

st.set_page_config(page_title="Progress", page_icon="📈", layout="wide")
sidebar()
st.title("📈 Progress & streak")

p = current_profile()
if p is None:
    st.warning("Create a profile first.")
    st.stop()
log = store.load_log(profile_name())
today = date.today()

# ---- Streak & check-in ----
c1, c2 = st.columns([1, 2])
with c1:
    st.metric("Diet streak", f"{current_streak(log.checkins, today)} days",
              help="Consecutive days you followed the plan. A 'partly' day (a function, eating out) pauses the streak "
                   "instead of breaking it.")
with c2:
    status = st.radio("Did you follow today's plan?", ["yes", "partly", "no"], horizontal=True,
                      format_func={"yes": "Yes ✅", "partly": "Partly 🟡", "no": "No ❌"}.get)
    if st.button("Save today's check-in"):
        log = upsert_checkin(log, Checkin(day=today, status=status))
        store.save_log(profile_name(), log)
        st.rerun()

statuses = {c.day: c.status for c in log.checkins}
strip = " ".join({"yes": "🟩", "partly": "🟨", "no": "🟥"}.get(statuses.get(today - timedelta(days=i)), "⬜")
                 for i in range(13, -1, -1))
st.markdown(f"Last 14 days: {strip}")

# ---- Weight ----
show_weight = p.goal_type == "fitness" or p.target_weight_kg is not None
if show_weight:
    st.divider()
    st.subheader("Weight")
    with st.form("weigh_in"):
        a, b, c = st.columns(3)
        day = a.date_input("Date", today)
        kg = b.number_input("Weight (kg)", 25.0, 250.0, float(log.weights[-1].weight_kg if log.weights else p.weight_kg), 0.1)
        waist = c.number_input("Waist (cm, optional)", 0.0, 200.0, 0.0, 0.5)
        if st.form_submit_button("Log weight"):
            log = upsert_weight(log, WeightEntry(day=day, weight_kg=kg, waist_cm=waist or None))
            store.save_log(profile_name(), log)
            st.rerun()
    if log.weights:
        df = pd.DataFrame([{"day": w.day, "weight (kg)": w.weight_kg} for w in log.weights]).set_index("day")
        if p.target_weight_kg:
            df["target (kg)"] = p.target_weight_kg
        st.line_chart(df)
        first, last = log.weights[0].weight_kg, log.weights[-1].weight_kg
        a, b = st.columns(2)
        a.metric("Current", f"{last:.1f} kg", f"{last - first:+.1f} kg since {log.weights[0].day:%d %b}", delta_color="inverse")
        if p.target_weight_kg:
            b.metric("To goal", f"{abs(last - p.target_weight_kg):.1f} kg")
    else:
        st.caption("No weigh-ins yet.")
