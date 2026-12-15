"""Code checks that enforce prescription rules, calorie targets and budget (spec 5.2a).
Rules marked unverified are still enforced: the app never relaxes a rule on its own."""
import re

from core.models import Constraints, HardRule, MealPlan, Profile, Recipe
from core.targets import daily_kcal_limits, kcal_target

# Keys must match the list in prompts/extraction.md.
CATEGORY_TERMS: dict[str, list[str]] = {
    "dairy": ["milk", "paneer", "curd", "yogurt", "yoghurt", "dahi", "cheese", "butter", "ghee", "cream", "khoa",
              "khoya", "buttermilk", "lassi", "chaas", "chhaas", "malai", "whey", "rabri", "kulfi"],
    "added_sugar": ["sugar", "jaggery", "gur", "gud", "honey", "syrup", "sweetened", "candy", "mithai", "shakkar",
                    "mishri", "khand", "bura"],
    "fruit_juice": ["juice"],
    "refined_flour": ["maida", "refined flour", "white bread"],
    "fried": ["fried", "pakora", "bhaji", "puri", "samosa"],
    "high_fibre": ["bran", "whole wheat", "rajma", "chana", "broccoli", "cabbage", "peas", "millet"],
    "red_meat": ["mutton", "beef", "pork", "lamb"],
    "alcohol": ["wine", "beer", "rum", "whisky"],
    "gluten": ["wheat", "atta", "maida", "rava", "sooji", "suji", "barley"],
    # Not offered to the extraction prompt; derived from the profile's diet type (effective_constraints).
    "meat_fish": ["chicken", "mutton", "beef", "pork", "lamb", "fish", "prawn", "prawns", "shrimp", "crab", "meat",
                  "rohu", "salmon", "tuna", "keema", "sausage", "bacon", "ham"],
    "egg": ["egg", "eggs", "omelette", "anda"],
}
CATEGORY_SYNONYMS = {
    "sugar": "added_sugar", "sugars": "added_sugar", "sweets": "added_sugar",
    "milk_product": "dairy", "milk_products": "dairy", "milk_and_milk_products": "dairy",
    "juice": "fruit_juice", "juices": "fruit_juice", "fruit_juices": "fruit_juice",
    "low_residue": "high_fibre", "high_fiber": "high_fibre", "fibre": "high_fibre", "fiber": "high_fibre",
    "refined_flour_maida": "refined_flour", "fried_food": "fried", "fried_foods": "fried",
    "meat": "meat_fish", "non_veg": "meat_fish", "nonveg": "meat_fish",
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


def category_key(item: str) -> str | None:
    key = re.sub(r"[\s\-]+", "_", item.strip().lower())
    key = CATEGORY_SYNONYMS.get(key, key)
    return key if key in CATEGORY_TERMS else None


def effective_constraints(profile: Profile) -> Constraints:
    """Prescription rules plus allergies and diet type, as exclusion rules the checks enforce."""
    extra = [HardRule(kind="exclude", items=[a], source_quote=f"Allergy: {a}") for a in profile.allergies if a.strip()]
    if profile.diet_type in ("veg", "egg"):
        extra.append(HardRule(kind="exclude", items=["meat_fish"], source_quote=f"Diet: {profile.diet_type}"))
    if profile.diet_type == "veg":
        extra.append(HardRule(kind="exclude", items=["egg"], source_quote="Diet: veg"))
    return profile.constraints.model_copy(update={"hard": profile.constraints.hard + extra})


def find_exclusions(ingredient_names: list[str], c: Constraints) -> list[str]:
    violations = []
    for name in ingredient_names:
        words = _words(name)
        for rule in c.hard:
            if rule.kind != "exclude":
                continue
            for item in rule.items:
                key = category_key(item)
                terms = CATEGORY_TERMS[key] if key else [item]
                hit = next((t for t in terms if _contains(words, t)), None)
                if hit:
                    violations.append(f"'{name}' contains {hit} (excluded: {item})")
                    break
            else:
                continue
            break
    return violations


def check_recipe(recipe: Recipe, c: Constraints, meals_per_day: int = 1) -> list[str]:
    """Exclusions + per-meal limits; a per-day '<=' limit is checked against this meal's fair share of the day."""
    if recipe.nutrition is None:
        raise ValueError("compute recipe nutrition before checking it")
    v = [f"{recipe.meal_name}: {x}" for x in find_exclusions([i.name for i in recipe.ingredients], c)]
    for r in c.hard:
        if r.kind != "nutrient_limit":
            continue
        actual = getattr(recipe.nutrition, r.nutrient)
        if r.scope == "meal":
            ok = actual <= r.value if r.op == "<=" else actual >= r.value
            if not ok:
                v.append(f"{recipe.meal_name}: {r.nutrient} is {actual:g}, rule says {r.op} {r.value:g} per meal")
        elif r.op == "<=":
            # Calories are balanced over the day by the plan (lunch > snack), so no equal split for kcal.
            share = r.value if r.nutrient == "kcal" else r.value / max(1, meals_per_day)
            if actual > share:
                v.append(f"{recipe.meal_name}: {r.nutrient} is {actual:g}, over this meal's share ({share:g}) "
                         f"of the {r.value:g}/day limit")
    return v


def check_plan(plan: MealPlan, profile: Profile) -> list[str]:
    target = kcal_target(profile)
    rules = effective_constraints(profile)
    v = []
    for day in plan.days:
        for m in day.meals:
            v += [f"Day {day.day} {m.slot}: {x}"
                  for x in find_exclusions([i.name for i in m.key_ingredients], rules)]
        kcal = sum(m.est_kcal for m in day.meals)
        if abs(kcal - target) > KCAL_TOLERANCE * target:
            v.append(f"Day {day.day}: about {kcal:.0f} kcal, target is {target} kcal (±10%)")
        v += [f"Day {day.day}: about {kcal:.0f} kcal, over the prescribed limit of {limit:g} kcal/day"
              for limit in daily_kcal_limits(profile) if kcal > limit]
        cost = sum(m.est_cost_inr for m in day.meals)
        if cost > profile.budget_per_day_inr:
            v.append(f"Day {day.day}: costs ₹{cost:.0f}, over the ₹{profile.budget_per_day_inr:.0f}/day budget")
    return v
