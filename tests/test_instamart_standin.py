from core.cart import push_cart
from core.instamart import InstamartClient
from core.models import ProposedItem


async def test_get_addresses(standin_url):
    addrs = await InstamartClient(url=standin_url).get_addresses()
    assert addrs[0]["address_id"] == "addr_home"


async def test_search_returns_products(standin_url):
    products = await InstamartClient(url=standin_url).search_products("addr_home", "toor dal")
    assert len(products) >= 2
    assert all("toor" in p.name.lower() for p in products)


async def test_push_cart_merges_with_existing(standin_url):
    client = InstamartClient(url=standin_url)
    onion = (await client.search_products("addr_home", "onion"))[0]
    dal = (await client.search_products("addr_home", "toor dal"))[0]
    from core.models import CartLine
    await client.update_cart("addr_home", [CartLine(product_id=onion.product_id, sku_id=onion.sku_id,
                                                    name=onion.name, price_inr=onion.price_inr, quantity=1)])
    existing = await client.get_cart("addr_home")
    proposed = [ProposedItem(product_id=dal.product_id, sku_id=dal.sku_id, name=dal.name, pack=dal.pack,
                             price_inr=dal.price_inr, quantity=1, for_ingredient="toor dal", reason="r")]
    await push_cart(client, "addr_home", existing, proposed)
    ids = {l.product_id for l in await client.get_cart("addr_home")}
    assert ids == {onion.product_id, dal.product_id}
