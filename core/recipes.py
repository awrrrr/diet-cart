"""Recipe chain: planned meal -> Recipe; nutrition computed in code from the nutrition RAG; rule check + one revision."""
from langchain_core.prompts import ChatPromptTemplate

from core.checks import check_recipe, effective_constraints
from core.llm import get_llm, run_config
from core.models import PlannedMeal, Profile, Recipe
from core.nutrition import NutritionIndex, compute_nutrition
from core.planner import format_rules
from core.prompts import load_prompt_text

HUMAN = """Write the recipe for this planned meal.

Meal: {name} ({slot}, {time})
Why it was chosen: {description}
Key ingredients (one serving): {key_ingredients}
Diet type: {diet_type}. Dislikes: {dislikes}.

HARD RULES:
{hard_rules}
{feedback}"""


def generate_recipe(meal: PlannedMeal, profile: Profile, index: NutritionIndex, llm=None,
                    session_id: str | None = None, min_score: float = 0.75) -> tuple[Recipe, list[str]]:
    prompt = ChatPromptTemplate.from_messages([("system", load_prompt_text("recipe.md")), ("human", HUMAN)])
    chain = prompt | (llm or get_llm()).with_structured_output(Recipe)
    inputs = {
        "name": meal.name, "slot": meal.slot, "time": meal.time, "description": meal.description,
        "key_ingredients": ", ".join(f"{i.name} {i.grams:g} g" for i in meal.key_ingredients),
        "diet_type": profile.diet_type, "dislikes": ", ".join(profile.dislikes) or "none",
        "hard_rules": format_rules(profile), "feedback": "",
    }
    config = run_config("generate_recipe", session_id)

    def attempt() -> tuple[Recipe, list[str]]:
        r = chain.invoke(inputs, config=config)
        r = r.model_copy(update={"nutrition": compute_nutrition(r.ingredients, index, min_score=min_score)})
        return r, check_recipe(r, effective_constraints(profile), meals_per_day=len(profile.meal_slots) or 1)

    recipe, issues = attempt()
    if issues:
        inputs["feedback"] = "\nYour previous recipe broke the rules. Fix these problems and return the full recipe:\n" + \
            "\n".join(f"- {i}" for i in issues)
        recipe, issues = attempt()
    return recipe, issues
