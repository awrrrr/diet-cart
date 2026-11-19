from core.cart import below_minimum, cart_total, merge_cart
from core.models import CartLine, ProposedItem


def line(pid, qty, price=40.0):
    return CartLine(product_id=pid, sku_id=f"sku-{pid}", name=pid, price_inr=price, quantity=qty)


def prop(pid, qty, price=40.0):
    return ProposedItem(product_id=pid, sku_id=f"sku-{pid}", name=pid, pack="500 g", price_inr=price,
                        quantity=qty, for_ingredient="x", reason="r")


def test_merge_keeps_existing_lines():
    merged = merge_cart([line("X", 1)], [prop("Y", 2)])
    assert [(l.product_id, l.quantity) for l in merged] == [("X", 1), ("Y", 2)]


def test_merge_sums_same_product():
    merged = merge_cart([line("X", 1)], [prop("X", 2)])
    assert [(l.product_id, l.quantity) for l in merged] == [("X", 3)]


def test_merge_carries_sku_id():
    assert merge_cart([], [prop("Y", 1)])[0].sku_id == "sku-Y"


def test_merge_empty_existing():
    assert [(l.product_id, l.quantity) for l in merge_cart([], [prop("Y", 1)])] == [("Y", 1)]


def test_cart_total():
    assert cart_total([line("A", 2, 40), line("B", 1, 15)]) == 95.0


def test_below_minimum():
    assert below_minimum([line("A", 1, 95)]) is True
    assert below_minimum([line("A", 1, 99)]) is False
