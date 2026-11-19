from core.models import Constraints, Habits
from core.targets import kcal_target


def test_mifflin_male_maintain(make_profile):
    p = make_profile(sex="male", age=30, height_cm=175, weight_kg=80,
                     habits=Habits(exercise_days_per_week=3), weight_goal="maintain")
    assert kcal_target(p) == 2710


def test_female_lose_floors_at_1200(make_profile):
    p = make_profile(sex="female", age=32, height_cm=160, weight_kg=70, weight_goal="lose")
    assert kcal_target(p) == 1200


def test_gain_adds_300(make_profile):
    p = make_profile(sex="male", age=30, height_cm=175, weight_kg=80,
                     habits=Habits(exercise_days_per_week=3), weight_goal="gain")
    assert kcal_target(p) == 3010


def test_report_target_wins(make_profile):
    p = make_profile(constraints=Constraints(kcal_target_from_report=1600))
    assert kcal_target(p) == 1600


def test_override_wins_over_report(make_profile):
    p = make_profile(constraints=Constraints(kcal_target_from_report=1600), kcal_target_override=1800)
    assert kcal_target(p) == 1800
