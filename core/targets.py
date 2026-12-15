"""Daily calorie target: override > prescription > Mifflin-St Jeor x activity +/- goal."""
from core.models import Profile

KCAL_FLOOR = 1200
GOAL_ADJUST = {"lose": -500, "maintain": 0, "gain": 300}


def _activity_factor(days: int) -> float:
    if days == 0:
        return 1.2
    if days <= 2:
        return 1.375
    if days <= 4:
        return 1.55
    if days <= 6:
        return 1.725
    return 1.9


def daily_kcal_limits(p: Profile) -> list[float]:
    """Values of 'kcal <= N per day' rules (the model sometimes writes the report's target as such a rule)."""
    return [r.value for r in p.constraints.hard
            if r.kind == "nutrient_limit" and r.nutrient == "kcal" and r.scope == "day" and r.op == "<="]


def kcal_target(p: Profile) -> int:
    if p.kcal_target_override:
        return p.kcal_target_override
    if p.constraints.kcal_target_from_report:
        return p.constraints.kcal_target_from_report
    if limits := daily_kcal_limits(p):
        return int(min(limits))
    bmr = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age + (5 if p.sex == "male" else -161)
    kcal = bmr * _activity_factor(p.habits.exercise_days_per_week) + GOAL_ADJUST[p.weight_goal]
    return max(KCAL_FLOOR, int(kcal // 10 * 10))
