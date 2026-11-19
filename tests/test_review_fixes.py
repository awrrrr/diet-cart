"""Regression tests for the final-review findings (Important 1-9)."""
import pytest
from pydantic import ValidationError

from core.checks import check_plan, check_recipe, effective_constraints, find_exclusions
from core.models import (Constraints, DayPlan, HardRule, IngredientAmount, MealPlan, MealSlot, NutritionTotals,
                         PlannedMeal, Product, ProposedCart, ProposedItem, Recipe, RecipeIngredient)
from core.shopping_agent import filter_proposal


# --- 3. incomplete rules ---
def test_nutrient_limit_requires_fields():
    with pytest.raises(ValidationError):
        HardRule(kind="nutrient_limit", nutrient="carbs_g", op="<=", value=None, scope="meal", source_quote="q")


def test_exclude_requires_items():
    with pytest.raises(ValidationError):
        HardRule(kind="exclude", items=[], source_quote="q")


def test_constraints_moves_incomplete_rule_to_notes():
    c = Constraints.model_validate({"hard": [
        {"kind": "nutrient_limit", "nutrient": "carbs_g", "source_quote": "Limit carbs."},
        {"kind": "exclude", "items": ["dairy"], "source_quote": "No dairy."}]})
    assert [r.kind for r in c.hard] == ["exclude"]
    assert any("Limit carbs." in n for n in c.notes)


# --- 4. per-day limits ---
def _recipe(**nutr):
    return Recipe(meal_name="Dal", steps=["cook"], ingredients=[RecipeIngredient(name="toor dal", grams=50, display_qty="x")],
                  nutrition=NutritionTotals(**nutr))


SODIUM_DAY = Constraints(hard=[HardRule(kind="nutrient_limit", nutrient="sodium_mg", op="<=", value=2000, scope="day",
                                        source_quote="Salt less than 5 g per day.")])


def test_per_day_limit_checked_as_share_of_day():
    assert len(check_recipe(_recipe(sodium_mg=900), SODIUM_DAY, meals_per_day=4)) == 1   # share = 500
    assert check_recipe(_recipe(sodium_mg=400), SODIUM_DAY, meals_per_day=4) == []


def test_per_day_limit_single_meal_over_whole_day():
    assert len(check_recipe(_recipe(sodium_mg=2500), SODIUM_DAY)) == 1


# --- 5. category key normalisation ---
@pytest.mark.parametrize("key", ["added sugar", "Added Sugar", "added-sugar", "sugar"])
def test_category_key_variants(key):
    c = Constraints(hard=[HardRule(kind="exclude", items=[key], source_quote="q")])
    assert len(find_exclusions(["Jaggery powder"], c)) == 1


def test_milk_products_synonym():
    c = Constraints(hard=[HardRule(kind="exclude", items=["milk products"], source_quote="q")])
    assert len(find_exclusions(["Paneer"], c)) == 1


# --- 6. allergies and diet type ---
def test_effective_constraints_allergy(make_profile):
    c = effective_constraints(make_profile(allergies=["peanut"]))
    assert len(find_exclusions(["Roasted Peanuts"], c)) == 1


def test_effective_constraints_veg_excludes_meat_and_egg(make_profile):
    c = effective_constraints(make_profile(diet_type="veg"))
    assert len(find_exclusions(["Chicken breast", "Egg", "Rohu fish"], c)) == 3


def test_effective_constraints_egg_allows_egg(make_profile):
    c = effective_constraints(make_profile(diet_type="egg"))
    assert find_exclusions(["Egg"], c) == []
    assert len(find_exclusions(["Chicken"], c)) == 1


def test_check_plan_flags_allergy(make_profile):
    p = make_profile(allergies=["peanut"], kcal_target_override=1400)
    meal = PlannedMeal(slot="Lunch", time="13:00", name="Chutney", description="d",
                       key_ingredients=[IngredientAmount(name="peanuts", grams=20)],
                       est_kcal=1400, est_protein_g=1, est_carbs_g=1, est_fat_g=1)
    assert len(check_plan(MealPlan(days=[DayPlan(day=1, meals=[meal])]), p)) == 1


# --- 7. more dairy/sugar terms; out of stock ---
@pytest.mark.parametrize("name,cat", [("Amul Masti Chaas", "dairy"), ("Sweet lassi", "dairy"), ("Khoya", "dairy"),
                                      ("Malai", "dairy"), ("Whey protein", "dairy"), ("Mishri", "added_sugar"),
                                      ("Shakkar", "added_sugar"), ("Khand", "added_sugar")])
def test_more_category_terms(name, cat):
    c = Constraints(hard=[HardRule(kind="exclude", items=[cat], source_quote="q")])
    assert len(find_exclusions([name], c)) == 1


def test_out_of_stock_product_dropped_with_warning():
    seen = {"S1": Product(product_id="S1", name="Toor Dal", pack="500 g", price_inr=90, in_stock=False)}
    recipe = Recipe(meal_name="Dal", steps=["x"], ingredients=[RecipeIngredient(name="toor dal", grams=50, display_qty="x")])
    out = filter_proposal(ProposedCart(items=[ProposedItem(product_id="S1", name="x", pack="x", price_inr=1, quantity=1,
                                                           for_ingredient="toor dal", reason="r")]), seen, recipe, Constraints())
    assert out.items == [] and "out of stock" in out.warnings[0].lower()


# --- 1. agent thread per proposal ---
async def test_each_proposal_uses_fresh_agent_thread(monkeypatch):
    import core.shopping_agent as sa
    threads = []

    class FakeAgent:
        async def ainvoke(self, inp, config):
            threads.append(config["configurable"]["thread_id"])
            return {"structured_response": ProposedCart(items=[])}

    monkeypatch.setattr(sa, "create_agent", lambda *a, **k: FakeAgent())
    recipe = Recipe(meal_name="Dal", steps=["x"], ingredients=[RecipeIngredient(name="toor dal", grams=50, display_qty="x")])
    for _ in range(2):
        await sa.propose_cart(recipe, Constraints(), client=None, address_id="a", session_id="s1", llm=object())
    assert len(set(threads)) == 2 and all(t.startswith("s1:") for t in threads)


# --- 2. upload extracted once ---
def test_new_upload_only_once():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
    from state import is_new_upload
    session = {}
    assert is_new_upload("file-1", session) is True
    assert is_new_upload("file-1", session) is False
    assert is_new_upload("file-2", session) is True
