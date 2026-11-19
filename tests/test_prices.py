import pytest

from core.models import IngredientAmount
from core.prices import estimate_cost, load_catalogue

CAT = {"products": [
    {"displayName": "Tata Sampann Toor Dal", "tags": "arhar", "variations": [
        {"quantityDescription": "1 kg", "grams": 1000, "price": {"mrp": 180, "offerPrice": 160}},
        {"quantityDescription": "500 g", "grams": 500, "price": {"mrp": 100, "offerPrice": 90}}]},
]}


def test_estimate_cost_per_gram_uses_cheapest():
    assert estimate_cost([IngredientAmount(name="toor dal", grams=250)], CAT) == (40.0, False)


def test_estimate_cost_unmatched_uses_default():
    assert estimate_cost([IngredientAmount(name="unobtainium", grams=100)], CAT) == (25.0, True)


def test_load_catalogue_real_file():
    cat = load_catalogue()
    assert len(cat["products"]) > 100


def test_real_catalogue_prices_common_items():
    cost, est = estimate_cost([IngredientAmount(name="onion", grams=100),
                               IngredientAmount(name="moong dal", grams=50)], load_catalogue())
    assert est is False
    assert cost == pytest.approx(4.8 + 8.3, abs=0.2)
