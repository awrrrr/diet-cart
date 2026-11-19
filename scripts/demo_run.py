"""Scripted end-to-end run against the stand-in store (needs an LLM API key; LangFuse keys optional).
profile -> extract rules from the demo PDF -> 1-day plan -> first lunch -> recipe -> agent proposal -> push cart.
All steps share one session_id so LangFuse groups them into a single session."""
import asyncio
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import store  # noqa: E402
from core.cart import cart_total, push_cart  # noqa: E402
from core.extraction import extract_constraints, report_to_text  # noqa: E402
from core.instamart import InstamartClient  # noqa: E402
from core.llm import get_embeddings  # noqa: E402
from core.nutrition import NutritionIndex  # noqa: E402
from core.planner import generate_plan  # noqa: E402
from core.prices import load_catalogue  # noqa: E402
from core.recipes import generate_recipe  # noqa: E402
from core.shopping_agent import propose_cart  # noqa: E402


async def main() -> None:
    sid = f"demo-{uuid.uuid4().hex[:8]}"
    print(f"session {sid}")
    p = store.load_profile("demo")
    text = report_to_text((ROOT / "data/reports/demo_prescription.pdf").read_bytes(), "demo_prescription.pdf")
    p.constraints = extract_constraints(text, session_id=sid)
    print("rules:", [(r.kind, r.items or f"{r.nutrient}{r.op}{r.value}", r.verified) for r in p.constraints.hard])

    index = NutritionIndex.load(ROOT / "data/nutrition/faiss", get_embeddings())
    plan, issues = generate_plan(p, index, load_catalogue(), days=1, session_id=sid)
    print("plan:", [(m.slot, m.name, m.est_kcal, m.est_cost_inr) for m in plan.days[0].meals], "issues:", issues)

    lunch = next(m for m in plan.days[0].meals if m.slot.lower() == "lunch")
    recipe, r_issues = generate_recipe(lunch, p, index, session_id=sid)
    print("recipe:", recipe.meal_name, [i.name for i in recipe.ingredients], recipe.nutrition, r_issues)

    client = InstamartClient(url=os.getenv("STANDIN_URL", "http://127.0.0.1:8765/mcp"))
    proposal = await propose_cart(recipe, p.constraints, client, "addr_home", session_id=sid)
    print("proposal:", [(i.name, i.pack, i.price_inr) for i in proposal.items], "unmatched:", proposal.unmatched_ingredients)
    existing = await client.get_cart("addr_home")
    lines = await push_cart(client, "addr_home", existing, proposal.items)
    print(f"cart now: {[(l.name, l.quantity) for l in lines]}  total ₹{cart_total(lines):.0f}")


if __name__ == "__main__":
    server = subprocess.Popen([sys.executable, "-m", "standin_instamart.server"], cwd=ROOT)
    time.sleep(3)
    try:
        asyncio.run(main())
    finally:
        server.terminate()
