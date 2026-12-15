"""Creating and switching profiles on the Profile page."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core import store
from core.models import Constraints, HardRule, MealSlot, Profile

PAGE = str(Path(__file__).resolve().parent.parent / "app" / "pages" / "1_Profile.py")


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)
    store.save_profile(Profile(
        name="demo", age=32, sex="female", height_cm=160, weight_kg=72, goal_type="medical",
        meal_slots=[MealSlot(name="Lunch", time="13:00")], budget_per_day_inr=300,
        constraints=Constraints(hard=[HardRule(kind="exclude", items=["added_sugar"], source_quote="Avoid sugar.")],
                                kcal_target_from_report=1400)))
    return AppTest.from_file(PAGE, default_timeout=30).run()


def click(at, label):
    return next(b for b in at.button if b.label == label).click().run()


def named(at, name):
    next(t for t in at.text_input if t.label == "Name").set_value(name)
    return at


def picker(at):
    return next(s for s in at.sidebar.selectbox if s.label == "Profile")


def test_saved_profile_shows_up_and_is_selected_immediately(page):
    at = click(named(page, "Priya"), "Save profile")
    assert not at.exception, at.exception
    assert picker(at).options == ["demo", "priya"] and picker(at).value == "priya"
    assert any("Saved" in s.value for s in at.success)


def test_new_profile_starts_blank_without_the_old_rules(page):
    at = click(page, "New profile")
    assert next(t for t in at.text_input if t.label == "Name").value == ""
    at = click(named(at, "Priya"), "Save profile")
    assert not at.exception, at.exception
    saved = store.load_profile("priya")
    assert saved.constraints.hard == [] and saved.constraints.kcal_target_from_report is None
    assert picker(at).value == "priya"
    assert len(store.load_profile("demo").constraints.hard) == 1   # the demo profile is untouched


def test_new_profile_needs_a_name(page):
    at = click(click(page, "New profile"), "Save profile")
    assert any("name" in e.value.lower() for e in at.error)
    assert store.list_profiles() == ["demo"]


def test_new_profile_cannot_overwrite_an_existing_one(page):
    at = click(named(click(page, "New profile"), "Demo"), "Save profile")
    assert any("already" in e.value for e in at.error)
    assert len(store.load_profile("demo").constraints.hard) == 1


def test_picking_another_profile_leaves_new_profile_mode(page):
    store.save_profile(store.load_profile("demo").model_copy(update={"name": "aryan"}))
    at = click(page, "New profile")
    at = picker(at).set_value("aryan").run()
    assert next(t for t in at.text_input if t.label == "Name").value == "aryan"
