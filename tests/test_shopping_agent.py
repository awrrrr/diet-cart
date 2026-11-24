import pytest

from core.models import (Constraints, HardRule, Product, ProposedCart, ProposedItem, Recipe, RecipeIngredient)
from core.shopping_agent import filter_proposal

SEEN = {
    "S1": Product(product_id="S1", sku_id="K1", name="Tata Sampann Toor Dal", pack="500 g", price_inr=45),
    "S2": Product(product_id="S2", sku_id="K2", name="Fresho Onion", pack="500 g", price_inr=25),
    "S3": Product(product_id="S3", sku_id="K3", name="24 Mantra Organic Jaggery Powder", pack="500 g", price_inr=85),
}
RECIPE = Recipe(meal_name="Dal", steps=["cook"], ingredients=[
    RecipeIngredient(name=n, grams=50, display_qty="x") for n in ("toor dal", "onion", "hing")])
NO_SUGAR = Constraints(hard=[HardRule(kind="exclude", items=["added_sugar"], source_quote="Avoid added sugar.")])


def item(pid, ingredient, qty=1, price=10.0, name="whatever"):
    return ProposedItem(product_id=pid, name=name, pack="?", price_inr=price, quantity=qty,
                        for_ingredient=ingredient, reason="r")


def test_drops_unseen_product_ids():
    out = filter_proposal(ProposedCart(items=[item("S1", "toor dal"), item("fake_999", "onion")]), SEEN, RECIPE, Constraints())
    assert [i.product_id for i in out.items] == ["S1"]
    assert "onion" in out.unmatched_ingredients


def test_price_name_pack_sku_taken_from_seen_not_agent():
    [i] = filter_proposal(ProposedCart(items=[item("S1", "toor dal", price=10)]), SEEN, RECIPE, Constraints()).items
    assert (i.price_inr, i.name, i.pack, i.sku_id) == (45, "Tata Sampann Toor Dal", "500 g", "K1")


def test_missing_ingredient_listed_unmatched():
    out = filter_proposal(ProposedCart(items=[item("S1", "toor dal"), item("S2", "onion")]), SEEN, RECIPE, Constraints())
    assert out.unmatched_ingredients == ["hing"]


def test_excluded_product_removed_with_warning():
    out = filter_proposal(ProposedCart(items=[item("S3", "toor dal")]), SEEN, RECIPE, NO_SUGAR)
    assert out.items == []
    assert out.warnings and "Jaggery" in out.warnings[0]


def test_quantity_at_least_one():
    [i] = filter_proposal(ProposedCart(items=[item("S1", "toor dal", qty=0)]), SEEN, RECIPE, Constraints()).items
    assert i.quantity == 1


def test_duplicate_product_lines_combined():
    out = filter_proposal(ProposedCart(items=[item("S1", "toor dal"), item("S1", "toor dal")]), SEEN, RECIPE, Constraints())
    assert [(i.product_id, i.quantity) for i in out.items] == [("S1", 2)]


@pytest.mark.llm
async def test_propose_cart_against_standin(standin_url):
    from core.instamart import InstamartClient
    from core.shopping_agent import propose_cart
    r = Recipe(meal_name="Toor dal tadka", steps=["cook"], ingredients=[
        RecipeIngredient(name=n, grams=g, display_qty="x")
        for n, g in [("toor dal", 60), ("onion", 50), ("tomato", 50), ("cumin seeds", 2), ("sunflower oil", 5)]])
    cart = await propose_cart(r, NO_SUGAR, InstamartClient(url=standin_url), "addr_home", session_id="t")
    assert len(cart.items) >= 3
    assert not any("jaggery" in i.name.lower() for i in cart.items)


def test_rule_removed_ingredient_not_listed_as_not_found():
    recipe = Recipe(meal_name="Dal", steps=["cook"], ingredients=[
        RecipeIngredient(name=n, grams=5, display_qty="x") for n in ("toor dal", "jaggery")])
    out = filter_proposal(ProposedCart(items=[item("S1", "toor dal"), item("S3", "jaggery")]), SEEN, recipe, NO_SUGAR)
    assert out.unmatched_ingredients == []
    assert any("Jaggery" in w for w in out.warnings)
