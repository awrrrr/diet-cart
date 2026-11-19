"""Cart arithmetic and the ONLY code path that writes to the Instamart cart."""
from core.models import CartLine, ProposedItem

INSTAMART_MINIMUM_INR = 99.0


def merge_cart(existing: list[CartLine], proposed: list[ProposedItem]) -> list[CartLine]:
    """Existing lines are kept; a proposed product already in the cart has its quantity added."""
    merged = {l.product_id: l.model_copy() for l in existing}
    for p in proposed:
        if p.product_id in merged:
            merged[p.product_id].quantity += p.quantity
        else:
            merged[p.product_id] = CartLine(product_id=p.product_id, sku_id=p.sku_id, name=p.name,
                                            price_inr=p.price_inr, quantity=p.quantity)
    return list(merged.values())


def cart_total(lines: list[CartLine]) -> float:
    return round(sum(l.price_inr * l.quantity for l in lines), 2)


def below_minimum(lines: list[CartLine], minimum: float = INSTAMART_MINIMUM_INR) -> bool:
    return cart_total(lines) < minimum


async def push_cart(client, address_id: str, existing: list[CartLine],
                    proposed: list[ProposedItem]) -> list[CartLine]:
    """Merge with what is already in the cart, then replace the cart with the merged list.
    Call only after the user has confirmed the proposal."""
    return await client.update_cart(address_id, merge_cart(existing, proposed))
