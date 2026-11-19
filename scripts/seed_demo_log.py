"""Seed 4 weeks of plausible weigh-ins and check-ins for the demo profile (fictional data)."""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import store  # noqa: E402
from core.models import Checkin, ProgressLog, WeightEntry  # noqa: E402

random.seed(7)
today = date.today()
start = today - timedelta(days=27)
weights = [WeightEntry(day=start + timedelta(days=i), weight_kg=round(72 - 1.6 * i / 27 + random.uniform(-0.15, 0.15), 1))
           for i in range(0, 28, 3)]
checkins = []
for i in range(27):  # today left for the live demo
    d = start + timedelta(days=i)
    status = "no" if i == 9 else "partly" if i in (20, 21) else "yes"
    checkins.append(Checkin(day=d, status=status))
store.save_log("demo", ProgressLog(weights=weights, checkins=checkins))
print(f"seeded {len(weights)} weigh-ins and {len(checkins)} check-ins")
