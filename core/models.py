"""Shared Pydantic schemas: the contract between the 'brain' and 'hands' tracks."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, model_validator

Nutrient = Literal["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]


class HardRule(BaseModel):
    kind: Literal["exclude", "nutrient_limit"]
    items: list[str] = []              # exclude: ingredient names or CATEGORY_TERMS keys
    nutrient: Nutrient | None = None   # nutrient_limit only
    op: Literal["<=", ">="] | None = None
    value: float | None = None
    scope: Literal["meal", "day"] | None = None
    source_quote: str
    verified: bool = True              # False when quote not found in report text

    @model_validator(mode="after")
    def _complete(self):
        if self.kind == "nutrient_limit" and None in (self.nutrient, self.op, self.value, self.scope):
            raise ValueError("nutrient_limit needs nutrient, op, value and scope")
        if self.kind == "exclude" and not [i for i in self.items if i.strip()]:
            raise ValueError("exclude needs at least one item")
        return self


class SoftPref(BaseModel):
    text: str
    source_quote: str = ""


class Constraints(BaseModel):
    hard: list[HardRule] = []
    soft: list[SoftPref] = []
    notes: list[str] = []
    kcal_target_from_report: int | None = None

    @model_validator(mode="before")
    @classmethod
    def _incomplete_rules_to_notes(cls, data):
        """An incomplete rule (from the LLM or a half-filled table row) becomes a note instead of breaking everything."""
        if not isinstance(data, dict) or not data.get("hard"):
            return data
        hard, notes = [], list(data.get("notes") or [])
        for raw in data["hard"]:
            try:
                hard.append(raw if isinstance(raw, HardRule) else HardRule.model_validate(raw))
            except ValidationError:
                quote = raw.get("source_quote", "") if isinstance(raw, dict) else ""
                notes.append(f"Unclear rule (needs review): {quote}".strip())
        return {**data, "hard": hard, "notes": notes}


class Habits(BaseModel):
    alcohol: Literal["none", "occasional", "regular"] = "none"
    smoking: bool = False
    exercise_days_per_week: int = Field(0, ge=0, le=7)
    eats_out_per_week: int = Field(0, ge=0)
    social_notes: str = ""


class MealSlot(BaseModel):
    name: str
    time: str


class Profile(BaseModel):
    name: str
    age: int
    sex: Literal["male", "female"]
    height_cm: float
    weight_kg: float
    goal_type: Literal["medical", "fitness"]
    weight_goal: Literal["lose", "maintain", "gain"] = "maintain"
    target_weight_kg: float | None = None
    goals_text: str = ""
    diet_type: Literal["veg", "egg", "nonveg"] = "veg"
    cuisines: list[str] = []
    dislikes: list[str] = []
    allergies: list[str] = []
    habits: Habits = Habits()
    meal_slots: list[MealSlot]
    budget_per_day_inr: float
    constraints: Constraints = Constraints()
    kcal_target_override: int | None = None
    report_files: list[str] = []


class IngredientAmount(BaseModel):
    name: str
    grams: float


class PlannedMeal(BaseModel):
    slot: str
    time: str
    name: str
    description: str
    key_ingredients: list[IngredientAmount]
    est_kcal: float
    est_protein_g: float
    est_carbs_g: float
    est_fat_g: float
    est_cost_inr: float = 0.0
    cost_is_estimate: bool = False


class DayPlan(BaseModel):
    day: int
    meals: list[PlannedMeal]


class MealPlan(BaseModel):
    days: list[DayPlan]
    notes: str = ""


class RecipeIngredient(BaseModel):
    name: str
    grams: float
    display_qty: str


class NutritionTotals(BaseModel):
    kcal: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    fibre_g: float = 0
    sugar_g: float = 0
    sodium_mg: float = 0
    estimated_items: list[str] = []


class Recipe(BaseModel):
    meal_name: str
    servings: int = 1
    ingredients: list[RecipeIngredient]
    steps: list[str]
    nutrition: NutritionTotals | None = None


class Product(BaseModel):
    product_id: str                    # Instamart spinId (the cart-level variant id)
    sku_id: str = ""
    name: str
    pack: str
    pack_grams: float | None = None
    price_inr: float
    in_stock: bool = True


class CartLine(BaseModel):
    product_id: str                    # spinId
    sku_id: str = ""
    name: str
    price_inr: float
    quantity: int


class ProposedItem(BaseModel):
    product_id: str                    # spinId
    sku_id: str = ""
    name: str
    pack: str
    price_inr: float
    quantity: int
    for_ingredient: str
    reason: str


class ProposedCart(BaseModel):
    items: list[ProposedItem]
    unmatched_ingredients: list[str] = []
    warnings: list[str] = []


class WeightEntry(BaseModel):
    day: date
    weight_kg: float
    waist_cm: float | None = None


class Checkin(BaseModel):
    day: date
    status: Literal["yes", "partly", "no"]


class ProgressLog(BaseModel):
    weights: list[WeightEntry] = []
    checkins: list[Checkin] = []
