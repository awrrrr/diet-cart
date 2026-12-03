"""ReAct shopping agent (Unit IV): searches Instamart via MCP and PROPOSES a cart. It has no write tools.
Its output is then filtered in code so only real, rule-compliant, searched products survive."""
import json
import uuid

from langchain.agents import create_agent
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

from core.checks import find_exclusions
from core.instamart import InstamartClient
from core.llm import chat_models, run_config
from core.models import Constraints, Product, ProposedCart, ProposedItem, Recipe
from core.prompts import load_prompt_text

_checkpointer = InMemorySaver()  # short-term memory per session thread


def filter_proposal(raw: ProposedCart, seen: dict[str, Product], recipe: Recipe, constraints: Constraints) -> ProposedCart:
    """Keep only products the agent actually saw in search results, with prices/names from those results;
    drop rule-breaking products; combine duplicates; list ingredients left without a product."""
    kept: dict[str, ProposedItem] = {}
    banned: set[str] = set()   # ingredients whose product broke a rule: reported as a warning, not "not found"
    warnings = list(raw.warnings)
    for it in raw.items:
        prod = seen.get(it.product_id)
        if prod is None:
            continue
        if not prod.in_stock:
            warnings.append(f"Removed {prod.name}: out of stock")
            continue
        broken = find_exclusions([prod.name], constraints)
        if broken:
            warnings.append(f"Removed {prod.name}: {broken[0]}")
            banned.add(it.for_ingredient.strip().lower())
            continue
        if it.product_id in kept:
            kept[it.product_id].quantity += max(1, it.quantity)
            continue
        kept[it.product_id] = ProposedItem(product_id=prod.product_id, sku_id=prod.sku_id, name=prod.name,
                                           pack=prod.pack, price_inr=prod.price_inr, quantity=max(1, it.quantity),
                                           for_ingredient=it.for_ingredient, reason=it.reason)
    covered = {i.for_ingredient.strip().lower() for i in kept.values()}
    unmatched = [i.name for i in recipe.ingredients if i.name.strip().lower() not in covered | banned
                 and i.name.strip().lower() != "water"]
    return ProposedCart(items=list(kept.values()), unmatched_ingredients=unmatched, warnings=warnings)


async def propose_cart(recipe: Recipe, constraints: Constraints, client: InstamartClient, address_id: str,
                       session_id: str, llm=None) -> ProposedCart:
    seen: dict[str, Product] = {}

    @tool
    async def search_products(query: str) -> str:
        """Search Instamart for a grocery product. Returns JSON list of {product_id, name, pack, price_inr, in_stock}."""
        results = await client.search_products(address_id, query)
        for p in results:
            seen[p.product_id] = p
        return json.dumps([{"product_id": p.product_id, "name": p.name, "pack": p.pack,
                            "price_inr": p.price_inr, "in_stock": p.in_stock} for p in results[:8]])

    @tool
    async def get_cart() -> str:
        """Read what is already in the person's Instamart cart. Returns JSON list of {product_id, name, quantity}."""
        lines = await client.get_cart(address_id)
        return json.dumps([{"product_id": l.product_id, "name": l.name, "quantity": l.quantity} for l in lines])

    if llm is not None:
        model, middleware = llm, ()
    else:  # main model + fallbacks (overloaded / out-of-quota models hand over to the next one)
        models = chat_models(temperature=0)
        model, middleware = models[0], ((ModelFallbackMiddleware(*models[1:]),) if len(models) > 1 else ())
    agent = create_agent(model, [search_products, get_cart], system_prompt=load_prompt_text("shopper.md"),
                         response_format=ProposedCart, checkpointer=_checkpointer, middleware=middleware)
    ingredients = "\n".join(f"- {i.name}: {i.grams:g} g ({i.display_qty})" for i in recipe.ingredients)
    message = (f"Recipe: {recipe.meal_name} (1 serving)\nIngredients:\n{ingredients}\n\n"
               f"HARD RULES:\n{format_rules_from(constraints)}\n\nPropose the cart.")
    # Fresh thread per proposal: `seen` is per call, so the agent must not reuse product IDs from an old thread.
    thread_id = f"{session_id}:{uuid.uuid4().hex[:8]}"
    config = {**run_config("propose_cart", session_id), "configurable": {"thread_id": thread_id},
              "recursion_limit": 60}
    result = await agent.ainvoke({"messages": [{"role": "user", "content": message}]}, config=config)
    return filter_proposal(result["structured_response"], seen, recipe, constraints)


def format_rules_from(constraints: Constraints) -> str:
    lines = [f"- avoid {', '.join(r.items)}" if r.kind == "exclude" else f"- {r.nutrient} {r.op} {r.value:g} per {r.scope}"
             for r in constraints.hard]
    return "\n".join(lines) or "- none"
