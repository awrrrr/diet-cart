import pytest

from core.instamart import InstamartClient, pack_grams, to_cart_lines, to_products


@pytest.mark.parametrize("desc,grams", [("500 g", 500), ("1 kg", 1000), ("1 L", 1000), ("500 ml", 500),
                                         ("2.5 kg", 2500), ("6 pcs", None)])
def test_pack_grams(desc, grams):
    assert pack_grams(desc) == grams


def test_to_products_flattens_variations_with_offer_price():
    data = {"products": [{"displayName": "Tata Toor Dal", "productId": "P1", "inStock": True, "variations": [
        {"spinId": "S1", "skuId": "K1", "quantityDescription": "500 g", "displayName": "Tata Toor Dal",
         "price": {"mrp": 100, "offerPrice": 90}, "isInStockAndAvailable": True}]}]}
    [p] = to_products(data)
    assert (p.product_id, p.sku_id, p.pack, p.pack_grams, p.price_inr) == ("S1", "K1", "500 g", 500, 90)


def test_to_cart_lines():
    data = {"items": [{"spinId": "S1", "skuId": "K1", "itemName": "Onion", "quantity": 2,
                       "discountedFinalPrice": 25, "mrp": 30}]}
    assert to_cart_lines(data)[0].model_dump() == {"product_id": "S1", "sku_id": "K1", "name": "Onion",
                                                   "price_inr": 25, "quantity": 2}


def test_disallowed_tool_raises():
    client = InstamartClient(url="http://unused", auth=None)
    with pytest.raises(PermissionError):
        client._check_tool("checkout")


def test_from_env_real_mode_uses_oauth(monkeypatch):
    monkeypatch.setenv("INSTAMART_MODE", "real")
    c = InstamartClient.from_env()
    assert c.url == "https://mcp.swiggy.com/im" and c.auth is not None


def test_from_env_defaults_to_standin(monkeypatch):
    monkeypatch.delenv("INSTAMART_MODE", raising=False)
    monkeypatch.delenv("STANDIN_URL", raising=False)
    c = InstamartClient.from_env()
    assert c.url == "http://127.0.0.1:8765/mcp" and c.auth is None
