import pytest

from core import store
from core.models import MealPlan, ProgressLog


@pytest.fixture(autouse=True)
def tmp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA_DIR", tmp_path)


def test_profile_save_load(make_profile):
    p = make_profile(name="Ananya Rao")
    store.save_profile(p)
    assert store.load_profile("Ananya Rao") == p


def test_list_profiles(make_profile):
    store.save_profile(make_profile(name="demo"))
    assert store.list_profiles() == ["demo"]


def test_load_plan_missing_returns_none():
    assert store.load_plan("nobody") is None


def test_plan_roundtrip():
    plan = MealPlan(days=[], notes="n")
    store.save_plan("demo", plan)
    assert store.load_plan("demo") == plan


def test_load_log_missing_returns_empty():
    assert store.load_log("nobody") == ProgressLog()
