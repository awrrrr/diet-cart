from core.models import Constraints, HardRule, MealSlot, Profile


def test_profile_roundtrip_json():
    p = Profile(
        name="Test", age=30, sex="female", height_cm=160, weight_kg=60,
        goal_type="medical", meal_slots=[MealSlot(name="Lunch", time="13:00")],
        budget_per_day_inr=300,
        constraints=Constraints(hard=[HardRule(kind="exclude", items=["dairy"], source_quote="avoid dairy")]),
    )
    assert Profile.model_validate_json(p.model_dump_json()) == p
