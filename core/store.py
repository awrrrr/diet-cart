"""JSON-file persistence under data/ (profiles, plans, progress logs)."""
from pathlib import Path

from core.models import MealPlan, Profile, ProgressLog

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _slug(name: str) -> str:
    return name.strip().lower().replace(" ", "_")


def _path(kind: str, name: str) -> Path:
    d = DATA_DIR / kind
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{_slug(name)}.json"


def save_profile(p: Profile) -> None:
    _path("profiles", p.name).write_text(p.model_dump_json(indent=2), encoding="utf-8")


def load_profile(name: str) -> Profile:
    return Profile.model_validate_json(_path("profiles", name).read_text(encoding="utf-8"))


def list_profiles() -> list[str]:
    d = DATA_DIR / "profiles"
    return sorted(f.stem for f in d.glob("*.json")) if d.exists() else []


def save_plan(profile_name: str, plan: MealPlan) -> None:
    _path("plans", profile_name).write_text(plan.model_dump_json(indent=2), encoding="utf-8")


def load_plan(profile_name: str) -> MealPlan | None:
    f = _path("plans", profile_name)
    return MealPlan.model_validate_json(f.read_text(encoding="utf-8")) if f.exists() else None


def load_log(profile_name: str) -> ProgressLog:
    f = _path("logs", profile_name)
    return ProgressLog.model_validate_json(f.read_text(encoding="utf-8")) if f.exists() else ProgressLog()


def save_log(profile_name: str, log: ProgressLog) -> None:
    _path("logs", profile_name).write_text(log.model_dump_json(indent=2), encoding="utf-8")
