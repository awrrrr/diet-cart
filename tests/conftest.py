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


import os
import socket
import subprocess
import sys
import time
from pathlib import Path


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def standin_url(tmp_path):
    """Run the stand-in Instamart MCP server in a subprocess with a temp cart file."""
    port = _free_port()
    env = {**os.environ, "STANDIN_PORT": str(port), "STANDIN_CART_PATH": str(tmp_path / "cart.json")}
    root = Path(__file__).resolve().parent.parent
    proc = subprocess.Popen([sys.executable, "-m", "standin_instamart.server"], cwd=root, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 15
    while time.time() < deadline:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.2)
    else:
        proc.kill()
        pytest.fail("stand-in server did not start")
    yield f"http://127.0.0.1:{port}/mcp"
    proc.terminate()
    proc.wait(timeout=5)


SMALL_FOODS_CSV = """name,category,aliases,kcal,protein_g,carbs_g,fat_g,fibre_g,sugar_g,sodium_mg
Paneer,dairy,,258,18.9,12.4,14.8,0,2.6,22
"Ragi",cereal,ragi flour;finger millet,321,7.2,66.8,1.9,11.2,0.6,4
"Red gram, dal",pulse,toor dal,331,21.7,55.2,1.6,9.1,2.1,18
"Onion, big",veg,onion,48,1.5,8.9,0.2,2.5,4.5,4
"""


@pytest.fixture
def small_index(tmp_path):
    from langchain_core.embeddings import DeterministicFakeEmbedding
    from core.nutrition import NutritionIndex
    f = tmp_path / "foods.csv"
    f.write_text(SMALL_FOODS_CSV)
    return NutritionIndex.from_csv(f, DeterministicFakeEmbedding(size=32))
