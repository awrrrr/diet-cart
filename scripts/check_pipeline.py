"""Live end-to-end check, stopping BEFORE anything is written to a cart.
Checks: config -> nutrition index -> prescription extraction -> plan -> recipe -> shopping agent proposal.
Usage: .venv/bin/python scripts/check_pipeline.py [profile] (default: demo). Needs the stand-in store running
(the app starts it; or: .venv/bin/python -m standin_instamart.server)."""
import asyncio
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core import store  # noqa: E402
from core.checks import effective_constraints  # noqa: E402
from core.extraction import extract_constraints, report_to_text  # noqa: E402
from core.instamart import InstamartClient  # noqa: E402
from core.llm import get_embeddings, model_names  # noqa: E402
from core.nutrition import NutritionIndex  # noqa: E402
from core.planner import generate_plan  # noqa: E402
from core.prices import load_catalogue  # noqa: E402
from core.recipes import generate_recipe  # noqa: E402
from core.shopping_agent import propose_cart  # noqa: E402
from core.targets import kcal_target  # noqa: E402


def step(name, fn):
    t = time.time()
    try:
        out = fn()
        print(f"PASS  {name} ({time.time() - t:.0f}s)", flush=True)
        return out
    except Exception as e:
        print(f"FAIL  {name} ({time.time() - t:.0f}s): {type(e).__name__}: {str(e)[:300]}", flush=True)
        sys.exit(1)


def main(profile_name: str) -> None:
    print("models:", " -> ".join(model_names()), "| embeddings:", os.getenv("EMBED_MODEL"), flush=True)
    p = step(f"load profile '{profile_name}'", lambda: store.load_profile(profile_name))
    print(f"      target {kcal_target(p)} kcal/day, budget Rs {p.budget_per_day_inr:g}, diet {p.diet_type}, "
          f"{len(p.constraints.hard)} rules")
    idx = step("nutrition index loads + query", lambda: NutritionIndex.load(ROOT / "data/nutrition/faiss", get_embeddings()))
    print("      'toor dal' ->", idx.lookup("toor dal").name)
    if profile_name == "demo":
        text = report_to_text((ROOT / "data/reports/demo_prescription.pdf").read_bytes(), "rx.pdf")
        c = step("extract rules from demo prescription", lambda: extract_constraints(text))
        print("      rules:", [(r.kind, r.items or f"{r.nutrient}{r.op}{r.value:g}/{r.scope}", r.verified) for r in c.hard])
        p.constraints = c
    plan, issues = step("generate 1-day plan", lambda: generate_plan(p, idx, load_catalogue(), days=1))
    for m in plan.days[0].meals:
        print(f"      {m.time} {m.slot}: {m.name} (~{m.est_kcal:.0f} kcal, Rs {m.est_cost_inr:.0f})")
    print("      day total:", round(sum(m.est_kcal for m in plan.days[0].meals)), "kcal | issues:", issues or "none")
    meal = plan.days[0].meals[0]
    recipe, r_issues = step(f"recipe for '{meal.name}'", lambda: generate_recipe(meal, p, idx))
    n = recipe.nutrition
    print(f"      {len(recipe.ingredients)} ingredients, {n.kcal:.0f} kcal, {n.carbs_g:.0f} g carbs (IFCT) | "
          f"issues: {r_issues or 'none'}")
    client = InstamartClient(url=os.getenv("STANDIN_URL", "http://127.0.0.1:8765/mcp"))
    before = step("read stand-in cart", lambda: asyncio.run(client.get_cart("addr_home")))
    prop = step("shopping agent proposes a cart", lambda: asyncio.run(
        propose_cart(recipe, effective_constraints(p), client, "addr_home", session_id="check")))
    for i in prop.items:
        print(f"      {i.name} ({i.pack}) Rs {i.price_inr:g} for {i.for_ingredient}")
    print("      not found:", prop.unmatched_ingredients or "none", "| warnings:", prop.warnings or "none")
    after = asyncio.run(client.get_cart("addr_home"))
    print("PASS  cart untouched (no confirm step run)" if before == after else "FAIL  cart changed!")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "demo")
