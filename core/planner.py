"""Meal planner: LCEL chain (role prompt + few-shot) -> MealPlan, then code costs + checks, one revision."""
import json

from langchain_core.prompts import ChatPromptTemplate, FewShotChatMessagePromptTemplate

from core.checks import check_plan, effective_constraints, find_exclusions
from core.llm import get_llm, run_config
from core.models import MealPlan, Profile
from core.nutrition import NutritionIndex
from core.prices import estimate_cost
from core.prompts import PROMPTS_DIR, load_prompt_text
from core.targets import kcal_target

HUMAN = """Plan {days} day(s) of meals.

Person: {profile_summary}
Meal slots: {meal_slots}
Daily calorie target: {kcal_target} kcal
Daily food budget: ₹{budget}

HARD RULES (from the doctor/dietitian, quoted):
{hard_rules}

Soft preferences:
{soft_prefs}

Other notes from reports:
{notes}

Candidate foods (from the nutrition database, banned items already removed):
{candidates}
{feedback}"""


def format_rules(profile: Profile) -> str:
    lines = []
    for r in profile.constraints.hard:
        what = f"avoid {', '.join(r.items)}" if r.kind == "exclude" else f"{r.nutrient} {r.op} {r.value:g} per {r.scope}"
        lines.append(f"- {what}  (\"{r.source_quote}\")")
    lines += [f"- avoid {a} (allergy)" for a in profile.allergies]
    return "\n".join(lines) or "- none"


def _summary(p: Profile) -> str:
    h = p.habits
    return (f"{p.age}-year-old {p.sex}, {p.height_cm:g} cm, {p.weight_kg:g} kg; goal: {p.goal_type}, "
            f"{p.weight_goal} weight; {p.goals_text}. Diet: {p.diet_type}; cuisines: {', '.join(p.cuisines) or 'any'}; "
            f"dislikes: {', '.join(p.dislikes) or 'none'}. Habits: alcohol {h.alcohol}, "
            f"{'smoker' if h.smoking else 'non-smoker'}, exercises {h.exercise_days_per_week} days/week, "
            f"eats out {h.eats_out_per_week}x/week. {h.social_notes}")


def _prompt() -> ChatPromptTemplate:
    examples = json.loads((PROMPTS_DIR / "plan_examples.json").read_text())
    few_shot = FewShotChatMessagePromptTemplate(
        examples=examples,
        example_prompt=ChatPromptTemplate.from_messages([("human", "{situation}"), ("ai", "{meal}")]),
    )
    return ChatPromptTemplate.from_messages([("system", load_prompt_text("planner.md")), few_shot, ("human", HUMAN)])


def apply_costs(plan: MealPlan, catalogue: dict) -> MealPlan:
    plan = plan.model_copy(deep=True)
    for day in plan.days:
        for m in day.meals:
            m.est_cost_inr, m.cost_is_estimate = estimate_cost(m.key_ingredients, catalogue)
    return plan


def generate_plan(profile: Profile, index: NutritionIndex, catalogue: dict, days: int = 7, llm=None,
                  session_id: str | None = None, on_day=None) -> tuple[MealPlan, list[str]]:
    """Plans one day per request: a whole week in one request is slow enough to time out.
    Each day gets its own check and one revision. on_day(done, total) reports progress."""
    query = f"{profile.diet_type} {' '.join(profile.cuisines)} {profile.goals_text}"
    candidates = [f.name for f in index.search(query, k=40)
                  if not find_exclusions([f.name], effective_constraints(profile))]
    base = {
        "days": 1, "profile_summary": _summary(profile),
        "meal_slots": ", ".join(f"{s.name} {s.time}" for s in profile.meal_slots),
        "kcal_target": kcal_target(profile), "budget": f"{profile.budget_per_day_inr:g}",
        "hard_rules": format_rules(profile),
        "soft_prefs": "\n".join(f"- {s.text}" for s in profile.constraints.soft) or "- none",
        "notes": "\n".join(f"- {n}" for n in profile.constraints.notes) or "- none",
        "candidates": ", ".join(candidates),
    }
    chain = _prompt() | (llm or get_llm()).with_structured_output(MealPlan)
    config = run_config("generate_plan", session_id)

    def attempt(number: int, feedback: str) -> tuple[MealPlan, list[str]]:
        one = chain.invoke({**base, "feedback": feedback}, config=config)
        day = one.days[0].model_copy(update={"day": number})
        one = apply_costs(one.model_copy(update={"days": [day]}), catalogue)
        return one, check_plan(one, profile)

    planned, all_issues = [], []
    for number in range(1, days + 1):
        eaten = [m.name for d in planned for m in d.meals]
        vary = f"\nAlready planned for earlier days (choose different dishes): {', '.join(eaten)}" if eaten else ""
        one, issues = attempt(number, vary)
        if issues:
            one, issues = attempt(number, vary + "\nYour previous plan had problems. Fix these problems and return "
                                  "the full plan again:\n" + "\n".join(f"- {i}" for i in issues))
        planned += one.days
        all_issues += issues
        if on_day:
            on_day(number, days)
    return MealPlan(days=planned), all_issues
