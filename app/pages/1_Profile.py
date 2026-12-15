import sys  # noqa: E401
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # app/ (for `state`)
import state  # noqa: F401,E402
import pandas as pd
import streamlit as st

from core import store
from core.extraction import extract_constraints, report_to_text
from core.models import Constraints, Habits, HardRule, MealSlot, Profile, SoftPref
from core.targets import kcal_target
from pydantic import ValidationError  # noqa: E402
from state import ROOT, current_profile, friendly_error, is_new_upload, reset_profile_edits, session_id, sidebar

st.set_page_config(page_title="Profile", page_icon="🧾", layout="wide")
sidebar()
st.title("🧾 Profile & prescription")

if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))
if st.button("New profile", icon="➕", help="Start from a blank form"):
    reset_profile_edits()
    st.session_state.creating_profile = True
creating = st.session_state.get("creating_profile", False)
if creating:
    st.info("New profile: fill in the form below, give it a name and press **Save profile**. "
            "A prescription is optional.")

p = None if creating else current_profile()
if p is None:
    p = Profile(name="", age=30, sex="female", height_cm=160, weight_kg=60, goal_type="fitness",
                meal_slots=[MealSlot(name="Breakfast", time="08:00"), MealSlot(name="Lunch", time="13:00"),
                            MealSlot(name="Dinner", time="20:00")], budget_per_day_inr=300)

RULE_COLS = ["confirm", "verified", "kind", "items", "nutrient", "op", "value", "scope", "source_quote"]


def rules_df(c: Constraints) -> pd.DataFrame:
    return pd.DataFrame([{"confirm": r.verified, "verified": r.verified, "kind": r.kind, "items": ", ".join(r.items),
                          "nutrient": r.nutrient, "op": r.op, "value": r.value, "scope": r.scope,
                          "source_quote": r.source_quote} for r in c.hard], columns=RULE_COLS)


def df_rules(df: pd.DataFrame) -> tuple[list[HardRule], list[int]]:
    """Table rows -> rules. Returns (rules, numbers of incomplete rows that were not valid rules)."""
    rules, bad = [], []
    for n, row in enumerate(df.to_dict("records"), 1):
        if not row.get("kind"):
            continue
        clean = lambda v: None if v is None or (isinstance(v, float) and pd.isna(v)) or v == "" else v  # noqa: E731
        try:
            rules.append(HardRule(kind=row["kind"], items=[s.strip() for s in str(row.get("items") or "").split(",") if s.strip()],
                                  nutrient=clean(row.get("nutrient")), op=clean(row.get("op")), value=clean(row.get("value")),
                                  scope=clean(row.get("scope")), source_quote=str(row.get("source_quote") or ""),
                                  verified=bool(row.get("verified")) or bool(row.get("confirm"))))
        except ValidationError:
            bad.append(n)
    return rules, bad


# ---- Report upload & extraction ----
st.subheader("Prescription or report")
st.caption("Upload a PDF or photo. Dietary instructions are copied into rules with the exact quote they came from. "
           "Rules whose quote can't be found in the document are marked ⚠️ and need your confirmation.")
col_a, col_b = st.columns([3, 1])
upload = col_a.file_uploader("Report", type=["pdf", "png", "jpg", "jpeg"], label_visibility="collapsed")
use_demo = col_b.button("Use demo prescription", disabled=p.name != "demo")
if use_demo or (upload and is_new_upload(upload.file_id, st.session_state)):   # extract once per upload
    data, fname = (upload.getvalue(), upload.name) if (upload and not use_demo) else \
        ((ROOT / "data/reports/demo_prescription.pdf").read_bytes(), "demo_prescription.pdf")
    try:
        with st.spinner("Reading the report and extracting rules…"):
            text = report_to_text(data, fname)
            extracted = extract_constraints(text, session_id=session_id())
    except Exception as e:
        st.error("Couldn't read that report. " + friendly_error(e))
        st.stop()
    st.session_state.pending_constraints = extracted.model_dump()
    st.session_state.pending_report = fname
    st.session_state.pop("rules_editor", None)   # old row edits must not apply to the new rules
    st.success(f"Extracted {len(extracted.hard)} rules from {fname}. Review them below, then save.")

constraints = Constraints(**st.session_state["pending_constraints"]) if "pending_constraints" in st.session_state \
    else p.constraints

st.markdown("**Hard rules** (enforced in code on every plan, recipe and cart)")
edited = st.data_editor(
    rules_df(constraints), num_rows="dynamic", width="stretch", key="rules_editor",
    column_config={
        "confirm": st.column_config.CheckboxColumn("Confirm", help="Tick to accept a ⚠️ unverified rule"),
        "verified": st.column_config.CheckboxColumn("Quote found", disabled=True),
        "kind": st.column_config.SelectboxColumn("Kind", options=["exclude", "nutrient_limit"]),
        "nutrient": st.column_config.SelectboxColumn(options=["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]),
        "op": st.column_config.SelectboxColumn(options=["<=", ">="]),
        "scope": st.column_config.SelectboxColumn(options=["meal", "day"]),
        "source_quote": st.column_config.TextColumn("Quote from report", width="large"),
    })
unconfirmed = edited[(edited["verified"] == False) & (edited["confirm"] != True)]  # noqa: E712
if len(unconfirmed):
    st.warning(f"⚠️ {len(unconfirmed)} rule(s) have a quote that isn't in the document. Confirm or delete them before saving.")
soft_text = st.text_area("Soft preferences (one per line)", "\n".join(s.text for s in constraints.soft))
notes_text = st.text_area("Other notes from reports (one per line)", "\n".join(constraints.notes))
report_kcal = st.number_input("Calorie target stated in report (0 = none)", 0, 5000, constraints.kcal_target_from_report or 0, 50)

# ---- Profile form ----
st.subheader("About you")
with st.form("profile"):
    c1, c2, c3, c4 = st.columns(4)
    name = c1.text_input("Name", p.name)
    age = c2.number_input("Age", 10, 100, p.age)
    sex = c3.selectbox("Sex", ["female", "male"], index=["female", "male"].index(p.sex))
    goal_type = c4.selectbox("Reason", ["medical", "fitness"], index=["medical", "fitness"].index(p.goal_type))
    c1, c2, c3, c4 = st.columns(4)
    height = c1.number_input("Height (cm)", 100.0, 230.0, float(p.height_cm))
    weight = c2.number_input("Weight (kg)", 25.0, 250.0, float(p.weight_kg))
    weight_goal = c3.selectbox("Weight goal", ["lose", "maintain", "gain"], index=["lose", "maintain", "gain"].index(p.weight_goal))
    target_w = c4.number_input("Target weight (kg, 0 = none)", 0.0, 250.0, float(p.target_weight_kg or 0))
    goals_text = st.text_area("Goals / condition in your words", p.goals_text)
    c1, c2, c3 = st.columns(3)
    diet = c1.selectbox("Diet", ["veg", "egg", "nonveg"], index=["veg", "egg", "nonveg"].index(p.diet_type))
    cuisines = c2.text_input("Cuisines (comma-separated)", ", ".join(p.cuisines))
    budget = c3.number_input("Food budget per day (₹)", 50.0, 5000.0, float(p.budget_per_day_inr), 10.0)
    c1, c2 = st.columns(2)
    dislikes = c1.text_input("Dislikes", ", ".join(p.dislikes))
    allergies = c2.text_input("Allergies", ", ".join(p.allergies))
    st.markdown("**Habits**")
    c1, c2, c3, c4 = st.columns(4)
    alcohol = c1.selectbox("Alcohol", ["none", "occasional", "regular"], index=["none", "occasional", "regular"].index(p.habits.alcohol))
    smoking = c2.checkbox("Smoker", p.habits.smoking)
    ex_days = c3.slider("Exercise days / week", 0, 7, p.habits.exercise_days_per_week)
    out_meals = c4.number_input("Meals out / week", 0, 21, p.habits.eats_out_per_week)
    social = st.text_input("Social eating (functions, parties…)", p.habits.social_notes)
    st.markdown("**Meal times**")
    slots = st.data_editor(pd.DataFrame([s.model_dump() for s in p.meal_slots]), num_rows="dynamic", key="slots")
    override = st.number_input("Calorie target override (0 = automatic)", 0, 5000, p.kcal_target_override or 0, 50)
    saved = st.form_submit_button("Save profile", type="primary", disabled=len(unconfirmed) > 0)

split = lambda s: [x.strip() for x in s.split(",") if x.strip()]  # noqa: E731
rules_from_table, bad_rows = df_rules(edited)
if bad_rows:
    st.error(f"Row(s) {', '.join(map(str, bad_rows))} are incomplete (a limit needs nutrient, op, value and scope; "
             "an exclusion needs items) and won't be saved.")
if saved and not name.strip():
    st.error("Give the profile a name first.")
elif saved and creating and store.slug(name) in store.list_profiles():
    st.error(f"A profile called '{name}' already exists. Pick another name, or choose it in the sidebar to edit it.")
elif saved:
    new_c = Constraints(hard=rules_from_table, soft=[SoftPref(text=t) for t in soft_text.splitlines() if t.strip()],
                        notes=[t for t in notes_text.splitlines() if t.strip()], kcal_target_from_report=report_kcal or None)
    new_p = Profile(
        name=name.strip(), age=age, sex=sex, height_cm=height, weight_kg=weight, goal_type=goal_type, weight_goal=weight_goal,
        target_weight_kg=target_w or None, goals_text=goals_text, diet_type=diet, cuisines=split(cuisines),
        dislikes=split(dislikes), allergies=split(allergies),
        habits=Habits(alcohol=alcohol, smoking=smoking, exercise_days_per_week=ex_days, eats_out_per_week=out_meals,
                      social_notes=social),
        meal_slots=[MealSlot(name=r["name"], time=r["time"]) for r in slots.to_dict("records") if r.get("name")],
        budget_per_day_inr=budget, constraints=new_c, kcal_target_override=override or None,
        report_files=sorted(set(p.report_files + ([st.session_state["pending_report"]]
                                                  if "pending_report" in st.session_state else []))),
    )
    store.save_profile(new_p)
    reset_profile_edits()
    st.session_state.profile_name = store.slug(new_p.name)
    st.session_state.flash = f"Saved '{new_p.name}'. Daily calorie target: {kcal_target(new_p)} kcal. Next: open Plan."
    st.rerun()   # redraw so the sidebar list shows and selects it
else:
    st.metric("Daily calorie target", f"{kcal_target(p)} kcal",
              help="Override > prescription > Mifflin-St Jeor × activity, adjusted for your weight goal (min 1200).")
