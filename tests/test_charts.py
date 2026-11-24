import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from charts import weight_chart  # noqa: E402
from core.models import WeightEntry  # noqa: E402


def _spec(target):
    weights = [WeightEntry(day=date(2026, 11, d), weight_kg=w) for d, w in [(1, 72.0), (10, 71.2), (20, 70.4)]]
    return weight_chart(weights, target).to_dict()


def test_weight_axis_fits_data_not_zero():
    spec = _spec(64.0)
    y = spec["layer"][0]["encoding"]["y"]["scale"]
    assert y["zero"] is False
    assert y["domain"][0] <= 64.0 and y["domain"][0] > 50   # includes the target, not stretched to 0
    assert y["domain"][1] >= 72.0


def test_weight_chart_without_target():
    spec = _spec(None)
    assert len(spec["layer"]) == 1
    assert spec["layer"][0]["encoding"]["y"]["scale"]["domain"][0] > 60
