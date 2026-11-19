from core.models import Constraints, HardRule, IngredientAmount, PlannedMeal, Recipe, RecipeIngredient
from core.recipes import generate_recipe
from tests.fakes import FakeStructuredLLM

MEAL = PlannedMeal(slot="Breakfast", time="08:00", name="Ragi dosa", description="d",
                   key_ingredients=[IngredientAmount(name="ragi flour", grams=50)],
                   est_kcal=300, est_protein_g=8, est_carbs_g=40, est_fat_g=5)
DAIRY_FREE = Constraints(hard=[HardRule(kind="exclude", items=["dairy"], source_quote="Avoid dairy.")])


def recipe(*names_grams):
    return Recipe(meal_name="Ragi dosa", ingredients=[RecipeIngredient(name=n, grams=g, display_qty="x")
                                                      for n, g in names_grams], steps=["Mix", "Cook"])


def test_recipe_nutrition_filled_by_code(make_profile, small_index):
    llm = FakeStructuredLLM([recipe(("ragi flour", 100), ("onion", 50))])
    r, issues = generate_recipe(MEAL, make_profile(), small_index, llm=llm)
    assert r.nutrition.kcal == 321 + 24
    assert r.nutrition.estimated_items == []
    assert issues == []


def test_recipe_marks_unknown_ingredient_as_estimate(make_profile, small_index):
    llm = FakeStructuredLLM([recipe(("ragi flour", 100), ("unobtainium", 5))])
    r, _ = generate_recipe(MEAL, make_profile(), small_index, llm=llm, min_score=1.01)
    assert r.nutrition.estimated_items == ["unobtainium"]


def test_recipe_revises_once_on_violation(make_profile, small_index):
    llm = FakeStructuredLLM([recipe(("paneer", 50)), recipe(("ragi flour", 100))])
    r, issues = generate_recipe(MEAL, make_profile(constraints=DAIRY_FREE), small_index, llm=llm)
    assert issues == []
    assert [i.name for i in r.ingredients] == ["ragi flour"]
    assert "Fix these problems" in llm.calls[1].to_string()


def test_recipe_gives_up_after_one_revision(make_profile, small_index):
    llm = FakeStructuredLLM([recipe(("paneer", 50)), recipe(("paneer", 60))])
    r, issues = generate_recipe(MEAL, make_profile(constraints=DAIRY_FREE), small_index, llm=llm)
    assert len(issues) == 1 and len(llm.calls) == 2
