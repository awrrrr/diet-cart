import pytest

from core.checks import CATEGORY_TERMS, check_plan, check_recipe, find_exclusions
from core.models import (Constraints, DayPlan, HardRule, IngredientAmount, MealPlan, NutritionTotals,
                         PlannedMeal, Recipe, RecipeIngredient)


def excl(items):
    return Constraints(hard=[HardRule(kind="exclude", items=items, source_quote="q")])


PROMPT_KEYS = {"dairy", "added_sugar", "fruit_juice", "refined_flour", "fried", "high_fibre", "red_meat", "alcohol", "gluten"}


def test_category_keys_match_extraction_prompt():
    from core.prompts import load_prompt_text
    assert PROMPT_KEYS <= set(CATEGORY_TERMS)
    assert set(CATEGORY_TERMS) - PROMPT_KEYS == {"meat_fish", "egg"}   # derived from diet type, not prompts
    text = load_prompt_text("extraction.md")
    assert all(k in text for k in PROMPT_KEYS)


def test_category_dairy_matches_paneer_and_low_fat_milk():
    v = find_exclusions(["Paneer", "Low-fat Milk", "Rice"], excl(["dairy"]))
    assert len(v) == 2
    assert "Paneer" in v[0] and "Low-fat Milk" in v[1]


def test_category_added_sugar_matches_jaggery():
    assert len(find_exclusions(["Jaggery powder"], excl(["added_sugar"]))) == 1


def test_plain_item_exclusion_plural():
    assert len(find_exclusions(["Tomatoes"], excl(["tomato"]))) == 1


def test_no_false_positive_on_rice():
    assert find_exclusions(["Rice", "Toor dal"], excl(["dairy"])) == []


def test_unverified_rules_still_enforced():
    c = Constraints(hard=[HardRule(kind="exclude", items=["dairy"], source_quote="x", verified=False)])
    assert len(find_exclusions(["Paneer"], c)) == 1


def recipe(carbs, ingredients=("Ragi flour",)):
    return Recipe(meal_name="Ragi dosa", ingredients=[RecipeIngredient(name=n, grams=50, display_qty="x") for n in ingredients],
                  steps=["cook"], nutrition=NutritionTotals(carbs_g=carbs))


def test_check_recipe_meal_nutrient_limit():
    c = Constraints(hard=[HardRule(kind="nutrient_limit", nutrient="carbs_g", op="<=", value=45, scope="meal", source_quote="q")])
    v = check_recipe(recipe(60), c)
    assert len(v) == 1 and "carbs_g" in v[0]
    assert check_recipe(recipe(40), c) == []


def test_check_recipe_min_limit():
    c = Constraints(hard=[HardRule(kind="nutrient_limit", nutrient="protein_g", op=">=", value=15, scope="meal", source_quote="q")])
    assert len(check_recipe(recipe(30), c)) == 1


def test_check_recipe_exclusion():
    assert len(check_recipe(recipe(30, ("Paneer", "Ragi flour")), excl(["dairy"]))) == 1


def test_check_recipe_without_nutrition_raises():
    r = recipe(10)
    r.nutrition = None
    with pytest.raises(ValueError):
        check_recipe(r, Constraints())


def meal(kcal, cost, ingredients=("Ragi flour",)):
    return PlannedMeal(slot="Lunch", time="13:00", name="Meal", description="d",
                       key_ingredients=[IngredientAmount(name=n, grams=50) for n in ingredients],
                       est_kcal=kcal, est_protein_g=10, est_carbs_g=30, est_fat_g=5, est_cost_inr=cost)


def test_check_plan_day_kcal_out_of_range(make_profile):
    p = make_profile(kcal_target_override=1400, budget_per_day_inr=300)
    v = check_plan(MealPlan(days=[DayPlan(day=1, meals=[meal(900, 50), meal(800, 50)])]), p)
    assert len(v) == 1 and "kcal" in v[0]


def test_check_plan_within_tolerance(make_profile):
    p = make_profile(kcal_target_override=1400, budget_per_day_inr=300)
    assert check_plan(MealPlan(days=[DayPlan(day=1, meals=[meal(700, 50), meal(750, 50)])]), p) == []


def test_check_plan_over_budget(make_profile):
    p = make_profile(kcal_target_override=1400, budget_per_day_inr=300)
    v = check_plan(MealPlan(days=[DayPlan(day=1, meals=[meal(700, 200), meal(700, 150)])]), p)
    assert len(v) == 1 and "budget" in v[0]


def test_check_plan_exclusions(make_profile):
    p = make_profile(kcal_target_override=1400, constraints=excl(["dairy"]))
    v = check_plan(MealPlan(days=[DayPlan(day=1, meals=[meal(700, 50, ("Paneer",)), meal(700, 50)])]), p)
    assert len(v) == 1 and "Paneer" in v[0]


def test_check_plan_ignores_nutrient_limits(make_profile):
    c = Constraints(hard=[HardRule(kind="nutrient_limit", nutrient="carbs_g", op="<=", value=1, scope="meal", source_quote="q")])
    p = make_profile(kcal_target_override=1400, constraints=c)
    assert check_plan(MealPlan(days=[DayPlan(day=1, meals=[meal(700, 50), meal(700, 50)])]), p) == []


def test_whole_word_match_no_gur_in_yogurt():
    assert find_exclusions(["Greek yogurt"], excl(["added_sugar"])) == []


def test_multiword_term():
    assert len(find_exclusions(["White bread slices"], excl(["refined_flour"]))) == 1
