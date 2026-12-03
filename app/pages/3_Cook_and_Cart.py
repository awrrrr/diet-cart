import sys  # noqa: E401
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # app/ (for `state`)
import state  # noqa: F401,E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core.cart import below_minimum, cart_total, merge_cart, push_cart  # noqa: E402
from core.checks import effective_constraints  # noqa: E402
from core.instamart import run_sync  # noqa: E402
from core.models import CartLine, PlannedMeal, ProposedCart  # noqa: E402
from core.recipes import generate_recipe  # noqa: E402
from core.shopping_agent import propose_cart  # noqa: E402
from state import DISCLAIMER, current_profile, friendly_error, get_index, instamart_client, mode_label, session_id, sidebar  # noqa: E402

st.set_page_config(page_title="Cook & cart", page_icon="🛒", layout="wide")
sidebar()
st.title("🛒 Cook & cart")
st.info(DISCLAIMER)

p = current_profile()
if "selected_meal" not in st.session_state or p is None:
    st.write("Open **Plan** in the sidebar, pick a meal and press **Cook it myself**.")
    st.stop()
meal = PlannedMeal(**st.session_state.selected_meal)

# ---- Recipe ----
if st.session_state.get("recipe_for") != meal.name:
    try:
        index = get_index()
    except Exception as e:
        st.error(f"Can't load the nutrition database: {e}")
        st.stop()
    try:
        with st.spinner(f"Writing the recipe for {meal.name}…"):
            recipe, issues = generate_recipe(meal, p, index, session_id=session_id())
    except Exception as e:
        st.error("Couldn't write the recipe. " + friendly_error(e))
        st.stop()
    st.session_state.update(recipe=recipe.model_dump(), recipe_issues=issues, recipe_for=meal.name)
    st.session_state.pop("proposal", None)
from core.models import Recipe  # noqa: E402
recipe = Recipe(**st.session_state.recipe)

st.header(recipe.meal_name)
for issue in st.session_state.get("recipe_issues", []):
    st.error(f"Rule problem: {issue}")
left, right = st.columns([3, 2])
with left:
    st.subheader("Ingredients (1 serving)")
    st.dataframe(pd.DataFrame([{"ingredient": i.name, "amount": i.display_qty, "grams": i.grams} for i in recipe.ingredients]),
                 hide_index=True, width="stretch")
    st.subheader("Steps")
    st.markdown("\n".join(f"{n}. {s}" for n, s in enumerate(recipe.steps, 1)))
with right:
    st.subheader("Nutrition (from IFCT 2017)")
    n = recipe.nutrition
    st.dataframe(pd.DataFrame([{"nutrient": k, "amount": round(getattr(n, k), 1)} for k in
                               ["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]]),
                 hide_index=True, width="stretch")
    if n.estimated_items:
        st.caption("Not found in the database (estimate, not counted): " + ", ".join(n.estimated_items))

# ---- Shopping ----
st.divider()
st.subheader(f"Buy the ingredients · {mode_label()}")
client = instamart_client()
try:
    if "addresses" not in st.session_state:
        st.session_state.addresses = run_sync(client.get_addresses())
except Exception as e:
    st.error(f"Can't reach Instamart: {e}")
    st.stop()
addrs = st.session_state.addresses
addr = st.selectbox("Deliver to", addrs, format_func=lambda a: f"{a['label']} — {a['line']}")
address_id = addr["address_id"]

if st.button("Find ingredients on Instamart", type="primary"):
    try:
        with st.spinner("The shopping agent is searching Instamart…"):
            proposal = run_sync(propose_cart(recipe, effective_constraints(p), client, address_id,
                                             session_id=session_id()))
    except Exception as e:
        st.error("The shopping agent couldn't finish. " + friendly_error(e))
        st.stop()
    st.session_state.proposal = proposal.model_dump()
    st.session_state.pop("pushed_cart", None)

if "proposal" in st.session_state:
    proposal = ProposedCart(**st.session_state.proposal)
    st.markdown("**Proposed items** — untick anything you already have.")
    df = pd.DataFrame([{"add": True, "product": i.name, "pack": i.pack, "price ₹": i.price_inr, "qty": i.quantity,
                        "for": i.for_ingredient, "why": i.reason} for i in proposal.items])
    edited = st.data_editor(df, hide_index=True, width="stretch", disabled=["product", "pack", "price ₹", "for", "why"],
                            column_config={"qty": st.column_config.NumberColumn(min_value=1, max_value=10, step=1)})
    if proposal.unmatched_ingredients:
        st.caption("Not found on Instamart: " + ", ".join(proposal.unmatched_ingredients))
    for w in proposal.warnings:
        st.warning(w)

    chosen = [item.model_copy(update={"quantity": int(row["qty"])})
              for item, row in zip(proposal.items, edited.to_dict("records")) if row["add"]]
    try:
        existing = run_sync(client.get_cart(address_id))
    except Exception as e:
        st.error(f"Can't read your Instamart cart: {e}")
        st.stop()
    if existing:
        st.markdown("**Already in your cart (kept)**")
        st.dataframe(pd.DataFrame([{"product": l.name, "qty": l.quantity, "price ₹": l.price_inr} for l in existing]),
                     hide_index=True, width="stretch")
    merged = merge_cart(existing, chosen)
    total = cart_total(merged)
    st.metric("Cart total after adding", f"₹{total:.0f}")
    if below_minimum(merged):
        st.warning("Instamart needs a ₹99 minimum order. You can add more items in the Instamart app.")

    @st.dialog("Add these items to your Instamart cart?")
    def confirm():
        st.write(f"{len(chosen)} item(s) will be added. Items already in your cart stay. Total ≈ ₹{total:.0f}.")
        st.caption("Nothing is ordered or paid. You review and pay in the Instamart app.")
        yes, no = st.columns(2)
        if yes.button("Yes, add to cart", type="primary"):
            try:
                lines = run_sync(push_cart(client, address_id, existing, chosen))
            except Exception as e:
                st.error(f"Instamart didn't accept the cart update: {e}")
                st.stop()
            st.session_state.pushed_cart = [l.model_dump() for l in lines]
            st.session_state.pop("proposal", None)   # a proposal can only be added once
            st.session_state.confirming = False
            st.rerun()
        if no.button("Cancel"):
            st.session_state.confirming = False
            st.rerun()

    if st.button("Add to my Instamart cart", disabled=not chosen):
        st.session_state.confirming = True
    if st.session_state.get("confirming"):
        confirm()

if "pushed_cart" in st.session_state:
    lines = [CartLine(**l) for l in st.session_state.pushed_cart]
    st.success(f"Your Instamart cart now has {len(lines)} item(s), ₹{cart_total(lines):.0f}.")
    st.dataframe(pd.DataFrame([{"product": l.name, "qty": l.quantity, "price ₹": l.price_inr} for l in lines]),
                 hide_index=True, width="stretch")
    st.caption("Open the Instamart app to review and pay. This app never places orders.")
