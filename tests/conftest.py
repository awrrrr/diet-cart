import pytest

from core.models import MealSlot, Profile


@pytest.fixture
def make_profile():
    def _make(**kw):
        base = dict(name="demo", age=32, sex="female", height_cm=160, weight_kg=70,
                    goal_type="medical", meal_slots=[MealSlot(name="Lunch", time="13:00")],
                    budget_per_day_inr=300)
        base.update(kw)
        return Profile(**base)
    return _make
