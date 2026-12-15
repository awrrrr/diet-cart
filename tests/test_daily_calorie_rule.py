"""The model sometimes writes "Target 1400 kcal/day" as a rule (kcal <= 1400/day) instead of as the target.
Calories are a whole-day matter: lunch may be bigger than a snack. The day's plan enforces the limit."""
import pytest

from core.checks import check_plan, check_recipe
from core.models import (Constraints, DayPlan, HardRule, IngredientAmount, MealPlan, NutritionTotals,
                         PlannedMeal, Recipe, RecipeIngredient)
from core.targets import kcal_target


def kcal_rule(value=1400, op="<="):
    return HardRule(kind="nutrient_limit", nutrient="kcal", op=op, value=value, scope="day",
                    source_quote="Target 1400 kcal/day.")


def recipe(kcal):
    return Recipe(meal_name="Lunch", steps=["cook"], nutrition=NutritionTotals(kcal=kcal),
                  ingredients=[RecipeIngredient(name="toor dal", grams=50, display_qty="x")])


def day(*kcals):
    return MealPlan(days=[DayPlan(day=1, meals=[
        PlannedMeal(slot="Meal", time="13:00", name="Dal", description="d", est_kcal=k, est_protein_g=1,
                    est_carbs_g=1, est_fat_g=1, key_ingredients=[IngredientAmount(name="toor dal", grams=50)])
        for k in kcals])])


def test_normal_lunch_is_not_flagged_by_a_daily_calorie_rule():
    assert check_recipe(recipe(440), Constraints(hard=[kcal_rule()]), meals_per_day=4) == []


def test_single_meal_over_the_whole_day_is_still_flagged():
    assert len(check_recipe(recipe(1500), Constraints(hard=[kcal_rule()]), meals_per_day=4)) == 1


def test_daily_calorie_rule_sets_the_target(make_profile):
    assert kcal_target(make_profile(constraints=Constraints(hard=[kcal_rule(1400)]))) == 1400


def test_stated_target_wins_over_rule(make_profile):
    c = Constraints(hard=[kcal_rule(1500)], kcal_target_from_report=1400)
    assert kcal_target(make_profile(constraints=c)) == 1400


@pytest.mark.parametrize("kcals,violations", [((700, 690), 0), ((760, 740), 1)])
def test_plan_enforces_the_daily_limit(make_profile, kcals, violations):
    # 1500 is inside the target's 10% tolerance, but over a hard 1400 limit
    p = make_profile(constraints=Constraints(hard=[kcal_rule(1400)]))
    assert len(check_plan(day(*kcals), p)) == violations
