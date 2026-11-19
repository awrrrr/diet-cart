import pytest

from standin_instamart import server


@pytest.fixture(autouse=True)
def tmp_cart(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "CART_PATH", tmp_path / "cart.json")


def _first_variation(query):
    p = server.search_products(query=query, addressId="addr_home")["data"]["products"][0]
    return p["variations"][0]


def test_get_addresses_has_default():
    data = server.get_addresses()["data"]
    assert data["addresses"][0]["id"] == "addr_home"
    assert data["resolution"]["defaultAddressId"] == "addr_home"


def test_search_matches_name_tokens():
    res = server.search_products(query="toor dal", addressId="addr_home")
    products = res["data"]["products"]
    assert res["success"] is True
    assert len(products) >= 2
    assert all("toor" in p["displayName"].lower() for p in products)


def test_search_matches_tags():
    names = [p["displayName"] for p in server.search_products(query="jeera")["data"]["products"]]
    assert any("Cumin" in n for n in names)


def test_search_response_hides_internal_grams():
    assert "grams" not in _first_variation("toor dal")


def test_search_no_match_returns_empty():
    assert server.search_products(query="unobtainium")["data"]["products"] == []


def test_update_cart_replaces_whole_cart():
    a, b = _first_variation("toor dal"), _first_variation("onion")
    server.update_cart(items=[{"spinId": a["spinId"], "skuId": a["skuId"], "quantity": 1}], selectedAddressId="addr_home")
    server.update_cart(items=[{"spinId": b["spinId"], "skuId": b["skuId"], "quantity": 2}], selectedAddressId="addr_home")
    items = server.get_cart()["data"]["items"]
    assert [(i["spinId"], i["quantity"]) for i in items] == [(b["spinId"], 2)]


def test_update_cart_unknown_spin_is_error():
    res = server.update_cart(items=[{"spinId": "nope", "skuId": "nope", "quantity": 1}])
    assert res["success"] is False


def test_cart_total_amount():
    a = _first_variation("toor dal")
    res = server.update_cart(items=[{"spinId": a["spinId"], "skuId": a["skuId"], "quantity": 2}])
    assert float(res["data"]["cartTotalAmount"]) == 2 * a["price"]["offerPrice"]


def test_cart_persists_to_file():
    a = _first_variation("onion")
    server.update_cart(items=[{"spinId": a["spinId"], "skuId": a["skuId"], "quantity": 1}])
    assert server.CART_PATH.exists()
    assert server.get_cart()["data"]["items"][0]["spinId"] == a["spinId"]
