"""Render each Streamlit page headlessly (no LLM calls happen on load) and check for exceptions."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parent.parent / "app"


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    import shutil
    from core import store
    (tmp_path / "profiles").mkdir()
    shutil.copy(store.DATA_DIR / "profiles" / "demo.json", tmp_path / "profiles" / "demo.json")
    (tmp_path / "logs").mkdir()
    shutil.copy(store.DATA_DIR / "logs" / "demo.json", tmp_path / "logs" / "demo.json")
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)


@pytest.mark.parametrize("page", ["Home.py", "pages/1_Profile.py", "pages/2_Plan.py", "pages/3_Cook_and_Cart.py", "pages/4_Progress.py"])
def test_page_renders(page):
    at = AppTest.from_file(str(APP / page), default_timeout=30).run()
    assert not at.exception, at.exception


def _cook_page_state(at, standin_products):
    from core.models import IngredientAmount, NutritionTotals, PlannedMeal, ProposedCart, ProposedItem, Recipe, RecipeIngredient
    meal = PlannedMeal(slot="Lunch", time="13:00", name="Toor dal", description="d",
                       key_ingredients=[IngredientAmount(name="toor dal", grams=60)],
                       est_kcal=300, est_protein_g=12, est_carbs_g=40, est_fat_g=5)
    recipe = Recipe(meal_name="Toor dal", steps=["Cook"], nutrition=NutritionTotals(kcal=300),
                    ingredients=[RecipeIngredient(name="toor dal", grams=60, display_qty="1/3 cup")])
    dal = standin_products[0]
    proposal = ProposedCart(items=[ProposedItem(product_id=dal.product_id, sku_id=dal.sku_id, name=dal.name,
                                                pack=dal.pack, price_inr=dal.price_inr, quantity=1,
                                                for_ingredient="toor dal", reason="smallest pack")])
    at.session_state["selected_meal"] = meal.model_dump()
    at.session_state["recipe"] = recipe.model_dump()
    at.session_state["recipe_for"] = "Toor dal"
    at.session_state["recipe_issues"] = []
    at.session_state["proposal"] = proposal.model_dump()


def test_cook_page_confirm_adds_to_cart_and_keeps_existing(standin_url, monkeypatch):
    from core.instamart import InstamartClient, run_sync
    from core.models import CartLine
    monkeypatch.setenv("STANDIN_URL", standin_url)
    monkeypatch.setenv("INSTAMART_MODE", "standin")
    client = InstamartClient(url=standin_url)
    onion = run_sync(client.search_products("addr_home", "onion"))[0]
    run_sync(client.update_cart("addr_home", [CartLine(product_id=onion.product_id, sku_id=onion.sku_id,
                                                       name=onion.name, price_inr=onion.price_inr, quantity=1)]))
    dal_products = run_sync(client.search_products("addr_home", "toor dal"))

    at = AppTest.from_file(str(APP / "pages/3_Cook_and_Cart.py"), default_timeout=30)
    _cook_page_state(at, dal_products)
    at.run()
    assert not at.exception, at.exception
    assert any("Already in your cart" in m.value for m in at.markdown)
    # nothing written before confirmation
    assert {l.product_id for l in run_sync(client.get_cart("addr_home"))} == {onion.product_id}

    next(b for b in at.button if b.label == "Add to my Instamart cart").click().run()
    next(b for b in at.button if b.label == "Yes, add to cart").click().run()
    assert not at.exception, at.exception
    assert {l.product_id for l in run_sync(client.get_cart("addr_home"))} == {onion.product_id, dal_products[0].product_id}
    # the same proposal can't be added twice
    assert not any(b.label == "Add to my Instamart cart" for b in at.button)


def test_cook_page_shows_error_when_recipe_generation_fails(monkeypatch):
    import core.recipes
    import sys
    sys.path.insert(0, str(APP))
    import state
    from core.models import IngredientAmount, PlannedMeal

    def boom(*a, **k):
        raise RuntimeError("rate limited")
    monkeypatch.setattr(core.recipes, "generate_recipe", boom)
    monkeypatch.setattr(state, "get_index", lambda: object())
    at = AppTest.from_file(str(APP / "pages/3_Cook_and_Cart.py"), default_timeout=30)
    at.session_state["selected_meal"] = PlannedMeal(slot="Lunch", time="13:00", name="Dal", description="d",
        key_ingredients=[IngredientAmount(name="toor dal", grams=60)], est_kcal=300, est_protein_g=1,
        est_carbs_g=1, est_fat_g=1).model_dump()
    at.run()
    assert not at.exception, at.exception
    assert any("rate limited" in e.value for e in at.error)


def test_plan_page_shows_error_when_model_fails(monkeypatch):
    import sys
    import core.planner
    sys.path.insert(0, str(APP))
    import state

    def overloaded(*a, **k):
        raise RuntimeError("503 UNAVAILABLE: model is experiencing high demand")
    monkeypatch.setattr(core.planner, "generate_plan", overloaded)
    monkeypatch.setattr(state, "get_index", lambda: object())
    at = AppTest.from_file(str(APP / "pages/2_Plan.py"), default_timeout=30).run()
    next(b for b in at.button if b.label == "Generate plan").click().run()
    assert not at.exception, at.exception
    assert any("high demand" in e.value for e in at.error)


def test_plan_page_defaults_to_one_day():
    at = AppTest.from_file(str(APP / "pages/2_Plan.py"), default_timeout=30).run()
    assert at.slider[0].value == 1
