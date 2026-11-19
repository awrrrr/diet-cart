"""Weigh-ins, daily adherence check-ins and the streak (a 'partly' day pauses the streak; it doesn't reset it)."""
from datetime import date, timedelta

from core.models import Checkin, ProgressLog, WeightEntry


def upsert_weight(log: ProgressLog, entry: WeightEntry) -> ProgressLog:
    weights = sorted([w for w in log.weights if w.day != entry.day] + [entry], key=lambda w: w.day)
    return log.model_copy(update={"weights": weights})


def upsert_checkin(log: ProgressLog, checkin: Checkin) -> ProgressLog:
    checkins = sorted([c for c in log.checkins if c.day != checkin.day] + [checkin], key=lambda c: c.day)
    return log.model_copy(update={"checkins": checkins})


def current_streak(checkins: list[Checkin], today: date) -> int:
    by_day = {c.day: c.status for c in checkins}
    day = today if today in by_day else today - timedelta(days=1)
    streak = 0
    while day in by_day and by_day[day] != "no":
        streak += by_day[day] == "yes"
        day -= timedelta(days=1)
    return streak
