from datetime import date

from core.models import Checkin, ProgressLog, WeightEntry
from core.progress import current_streak, upsert_checkin, upsert_weight


def d(day):
    return date(2026, 11, day)


def ci(day, status):
    return Checkin(day=d(day), status=status)


def test_streak_counts_consecutive_yes():
    assert current_streak([ci(18, "yes"), ci(19, "yes"), ci(20, "yes")], d(20)) == 3


def test_partly_pauses_not_resets():
    assert current_streak([ci(17, "yes"), ci(18, "partly"), ci(19, "yes"), ci(20, "yes")], d(20)) == 3


def test_no_resets():
    assert current_streak([ci(17, "yes"), ci(18, "no"), ci(19, "yes"), ci(20, "yes")], d(20)) == 2


def test_missing_day_breaks():
    assert current_streak([ci(17, "yes"), ci(19, "yes"), ci(20, "yes")], d(20)) == 2


def test_today_not_yet_logged_counts_from_yesterday():
    assert current_streak([ci(18, "yes"), ci(19, "yes")], d(20)) == 2


def test_empty_is_zero():
    assert current_streak([], d(20)) == 0


def test_unordered_input():
    assert current_streak([ci(20, "yes"), ci(18, "yes"), ci(19, "yes")], d(20)) == 3


def test_upsert_checkin_replaces_same_day():
    log = upsert_checkin(ProgressLog(checkins=[ci(20, "no")]), ci(20, "yes"))
    assert log.checkins == [ci(20, "yes")]


def test_upsert_weight_sorted_by_day():
    log = upsert_weight(ProgressLog(weights=[WeightEntry(day=d(20), weight_kg=70)]), WeightEntry(day=d(10), weight_kg=71))
    assert [w.day for w in log.weights] == [d(10), d(20)]


def test_upsert_weight_replaces_same_day():
    log = upsert_weight(ProgressLog(weights=[WeightEntry(day=d(20), weight_kg=70)]), WeightEntry(day=d(20), weight_kg=69.5))
    assert [w.weight_kg for w in log.weights] == [69.5]
