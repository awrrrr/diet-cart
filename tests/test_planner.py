import pytest

from core.models import Constraints, DayPlan, HardRule, IngredientAmount, MealPlan, PlannedMeal
from core.planner import apply_costs, generate_plan
from core.prices import load_catalogue
from tests.fakes import FakeStructuredLLM

CAT = load_catalogue()


def meal(kcal, ingredients=(("toor dal", 50), ("onion", 50))):
    return PlannedMeal(slot="Lunch", time="13:00", name="Dal", description="d",
                       key_ingredients=[IngredientAmount(name=n, grams=g) for n, g in ingredients],
                       est_kcal=kcal, est_protein_g=10, est_carbs_g=30, est_fat_g=5)


def plan(kcal_per_meal):
    return MealPlan(days=[DayPlan(day=1, meals=[meal(kcal_per_meal), meal(kcal_per_meal)])])


def test_apply_costs_fills_cost_and_flag():
    p = apply_costs(MealPlan(days=[DayPlan(day=1, meals=[meal(500), meal(500, (("unobtainium", 100),))])]), CAT)
    m1, m2 = p.days[0].meals
    assert m1.est_cost_inr > 0 and m1.cost_is_estimate is False
    assert m2.est_cost_inr == 25.0 and m2.cost_is_estimate is True


def test_generate_plan_revises_once_on_violation(make_profile, small_index):
    llm = FakeStructuredLLM([plan(1500), plan(700)])
    result, issues = generate_plan(make_profile(kcal_target_override=1400), small_index, CAT, days=1, llm=llm)
    assert issues == []
    assert result.days[0].meals[0].est_kcal == 700
    assert len(llm.calls) == 2
    assert "Fix these problems" in llm.calls[1].to_string()


def test_generate_plan_returns_violations_after_second_failure(make_profile, small_index):
    llm = FakeStructuredLLM([plan(1500), plan(1600)])
    result, issues = generate_plan(make_profile(kcal_target_override=1400), small_index, CAT, days=1, llm=llm)
    assert issues and len(llm.calls) == 2
    assert result.days[0].meals[0].est_kcal == 1600


def test_prompt_contains_rules_target_and_excludes_banned_candidates(make_profile, small_index):
    c = Constraints(hard=[HardRule(kind="exclude", items=["dairy"], source_quote="Avoid dairy.")])
    llm = FakeStructuredLLM([plan(700)])
    generate_plan(make_profile(kcal_target_override=1400, constraints=c), small_index, CAT, days=1, llm=llm)
    sent = llm.calls[0].to_string()
    assert "1400" in sent and "Avoid dairy." in sent
    assert "Paneer" not in sent.split("Candidate foods")[1]


@pytest.mark.llm
def test_generate_plan_demo():
    from core import store
    from core.checks import check_plan
    from core.llm import get_embeddings
    from core.nutrition import NutritionIndex
    p = store.load_profile("demo")
    idx = NutritionIndex.load("data/nutrition/faiss", get_embeddings())
    result, issues = generate_plan(p, idx, CAT, days=2)
    assert all("kcal" in i for i in check_plan(result, p))
