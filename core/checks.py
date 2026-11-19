"""Code checks that enforce prescription rules, calorie targets and budget (spec 5.2a).
Rules marked unverified are still enforced: the app never relaxes a rule on its own."""
import re

from core.models import Constraints, MealPlan, Profile, Recipe
from core.targets import kcal_target

# Keys must match the list in prompts/extraction.md.
CATEGORY_TERMS: dict[str, list[str]] = {
    "dairy": ["milk", "paneer", "curd", "yogurt", "yoghurt", "dahi", "cheese", "butter", "ghee", "cream", "khoa", "buttermilk"],
    "added_sugar": ["sugar", "jaggery", "gur", "gud", "honey", "syrup", "sweetened", "candy", "mithai"],
    "fruit_juice": ["juice"],
    "refined_flour": ["maida", "refined flour", "white bread"],
    "fried": ["fried", "pakora", "bhaji", "puri", "samosa"],
    "high_fibre": ["bran", "whole wheat", "rajma", "chana", "broccoli", "cabbage", "peas", "millet"],
    "red_meat": ["mutton", "beef", "pork", "lamb"],
    "alcohol": ["wine", "beer", "rum", "whisky"],
    "gluten": ["wheat", "atta", "maida", "rava", "sooji", "suji", "barley"],
}
KCAL_TOLERANCE = 0.10


def _stem(tok: str) -> str:
    for suf in ("ies", "oes", "es", "s"):
        if tok.endswith(suf) and len(tok) > len(suf) + 2:
            return tok[: -len(suf)] + {"ies": "y", "oes": "o"}.get(suf, "")
    return tok


def _words(text: str) -> list[str]:
    return [_stem(t) for t in re.findall(r"[a-z]+", text.lower())]


def _contains(name_words: list[str], term: str) -> bool:
    t = _words(term)
    return any(name_words[i:i + len(t)] == t for i in range(len(name_words) - len(t) + 1))


def find_exclusions(ingredient_names: list[str], c: Constraints) -> list[str]:
    violations = []
    for name in ingredient_names:
        words = _words(name)
        for rule in c.hard:
            if rule.kind != "exclude":
                continue
            for item in rule.items:
                terms = CATEGORY_TERMS.get(item.lower(), [item])
                hit = next((t for t in terms if _contains(words, t)), None)
                if hit:
                    violations.append(f"'{name}' contains {hit} (excluded: {item})")
                    break
            else:
                continue
            break
    return violations


def check_recipe(recipe: Recipe, c: Constraints) -> list[str]:
    if recipe.nutrition is None:
        raise ValueError("compute recipe nutrition before checking it")
    v = [f"{recipe.meal_name}: {x}" for x in find_exclusions([i.name for i in recipe.ingredients], c)]
    for r in c.hard:
        if r.kind == "nutrient_limit" and r.scope == "meal":
            actual = getattr(recipe.nutrition, r.nutrient)
            ok = actual <= r.value if r.op == "<=" else actual >= r.value
            if not ok:
                v.append(f"{recipe.meal_name}: {r.nutrient} is {actual:g}, rule says {r.op} {r.value:g} per meal")
    return v


def check_plan(plan: MealPlan, profile: Profile) -> list[str]:
    target = kcal_target(profile)
    v = []
    for day in plan.days:
        for m in day.meals:
            v += [f"Day {day.day} {m.slot}: {x}"
                  for x in find_exclusions([i.name for i in m.key_ingredients], profile.constraints)]
        kcal = sum(m.est_kcal for m in day.meals)
        if abs(kcal - target) > KCAL_TOLERANCE * target:
            v.append(f"Day {day.day}: about {kcal:.0f} kcal, target is {target} kcal (±10%)")
        cost = sum(m.est_cost_inr for m in day.meals)
        if cost > profile.budget_per_day_inr:
            v.append(f"Day {day.day}: costs ₹{cost:.0f}, over the ₹{profile.budget_per_day_inr:.0f}/day budget")
    return v
