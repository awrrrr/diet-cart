import sys  # noqa: E401
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # app/ (for `state`)
import state  # noqa: F401,E402
import streamlit as st

from core import store
from core.planner import generate_plan
from core.targets import kcal_target
from state import DISCLAIMER, current_profile, friendly_error, get_catalogue, get_index, profile_name, session_id, sidebar

st.set_page_config(page_title="Meal plan", page_icon="📅", layout="wide")
sidebar()
st.title("📅 Meal plan")
st.info(DISCLAIMER)

p = current_profile()
if p is None:
    st.warning("Create a profile first.")
    st.stop()

st.caption(f"Target **{kcal_target(p)} kcal/day** · budget **₹{p.budget_per_day_inr:g}/day** · "
           f"{len(p.constraints.hard)} prescription rules · {p.diet_type}")
c1, c2 = st.columns([1, 3])
days = c1.slider("Days", 1, 7, 1)
if c2.button("Generate plan", type="primary"):
    try:
        index = get_index()
    except Exception as e:  # missing index or API key
        st.error(f"Can't load the nutrition database: {e}")
        st.stop()
    try:
        bar = st.progress(0.0, text=f"Planning day 1 of {days}… (about 10-20 seconds per day)")
        with st.spinner("Checking calories, budget and your rules"):
            plan, issues = generate_plan(
                p, index, get_catalogue(), days=days, session_id=session_id(),
                on_day=lambda n, total: bar.progress(
                    n / total, text=f"Planning day {n + 1} of {total}…" if n < total else "Done"))
        bar.empty()
    except Exception as e:
        st.error(friendly_error(e))
        st.stop()
    store.save_plan(profile_name(), plan)
    st.session_state.plan_issues = issues

plan = store.load_plan(profile_name())
if plan is None:
    st.write("No plan yet. Choose how many days and press **Generate plan**.")
    st.stop()

for issue in st.session_state.get("plan_issues", []):
    st.warning(issue)

tabs = st.tabs([f"Day {d.day}" for d in plan.days])
for tab, day in zip(tabs, plan.days):
    with tab:
        kcal = sum(m.est_kcal for m in day.meals)
        cost = sum(m.est_cost_inr for m in day.meals)
        st.caption(f"≈ {kcal:.0f} kcal (estimate) · ≈ ₹{cost:.0f}")
        for i, m in enumerate(day.meals):
            with st.container(border=True):
                a, b = st.columns([3, 2])
                a.markdown(f"**{m.time} · {m.slot}: {m.name}**  \n{m.description}")
                a.caption("Ingredients: " + ", ".join(f"{x.name} {x.grams:g} g" for x in m.key_ingredients))
                b.markdown(f"est. **{m.est_kcal:.0f} kcal** · P {m.est_protein_g:.0f} g · C {m.est_carbs_g:.0f} g · "
                           f"F {m.est_fat_g:.0f} g  \n{'~' if m.cost_is_estimate else ''}₹{m.est_cost_inr:.0f}")
                x, y = b.columns(2)
                if x.button("Cook it myself", key=f"cook-{day.day}-{i}", type="primary"):
                    st.session_state.selected_meal = m.model_dump()
                    st.session_state.pop("recipe", None)
                    st.session_state.pop("proposal", None)
                    st.switch_page("pages/3_Cook_and_Cart.py")
                y.button("Order from a restaurant", key=f"order-{day.day}-{i}", disabled=True,
                         help="Coming later: restaurant ordering via Swiggy Food / Zomato")
st.caption("Calories and macros on this page are estimates; the recipe step recomputes them from the IFCT nutrition database.")
