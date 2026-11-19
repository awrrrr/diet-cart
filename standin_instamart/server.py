"""Local stand-in for Swiggy's Instamart MCP server (https://mcp.swiggy.com/im).

Mirrors the real tools' argument names and response shapes (from the Builders Club reference,
fetched 2026-11-20), so core/instamart.py parses both identically:

  get_addresses(page?, pageSize?, explicitAddressId?, selectedAddressId?)
      -> {success, data: {addresses: [{id, addressLine, phoneNumber, addressCategory?, addressTag?}],
                          pagination: {...}, resolution: {defaultAddressId, resolutionSource, ...}}}
  search_products(query, addressId?, offset?)
      -> {success, data: {nextOffset, products: [{displayName, brand, inStock, isAvail, productId,
            parentProductId, variations: [{spinId, skuId, quantityDescription, displayName, brandName,
            price: {mrp, offerPrice}, isInStockAndAvailable}]}]}}
  get_cart()
      -> {success, data: {selectedAddressDetails: {id, ...}, cartTotalAmount: str,
            items: [{spinId, skuId, productId, itemName, itemVariant, quantity, isInStockAndAvailable,
                     mrp, discountedFinalPrice}], billBreakdown: {...}}}
  update_cart(items: [{spinId, skuId, quantity}], selectedAddressId?)   # REPLACES the whole cart
      -> same shape as get_cart

Checkout, payment and order tools are deliberately NOT implemented.
"""
import copy
import json
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from core.prices import load_catalogue, matching_products

ROOT = Path(__file__).resolve().parent.parent
CART_PATH = Path(os.getenv("STANDIN_CART_PATH", ROOT / "data" / "standin_cart.json"))
CATALOGUE = load_catalogue()
PAGE_SIZE = 10

mcp = FastMCP("instamart-standin", host="127.0.0.1", port=int(os.getenv("STANDIN_PORT", "8765")))


def _ok(data: dict) -> dict:
    return {"success": True, "data": data}


def _err(message: str) -> dict:
    return {"success": False, "error": {"message": message}}


def _public(product: dict) -> dict:
    p = copy.deepcopy(product)
    for k in ("category", "tags"):
        p.pop(k, None)
    for v in p["variations"]:
        v.pop("grams", None)
    return p


def _by_spin() -> dict:
    return {v["spinId"]: (p, v) for p in CATALOGUE["products"] for v in p["variations"]}


def _load_cart() -> dict:
    if CART_PATH.exists():
        return json.loads(CART_PATH.read_text())
    return {"addressId": CATALOGUE["addresses"][0]["id"], "items": []}


def _cart_view(cart: dict) -> dict:
    addr = next((a for a in CATALOGUE["addresses"] if a["id"] == cart["addressId"]), CATALOGUE["addresses"][0])
    index = _by_spin()
    items, total = [], 0.0
    for line in cart["items"]:
        p, v = index[line["spinId"]]
        price = v["price"]["offerPrice"]
        total += price * line["quantity"]
        items.append({"spinId": v["spinId"], "skuId": v["skuId"], "productId": p["productId"],
                      "itemName": p["displayName"], "itemVariant": v["quantityDescription"],
                      "quantity": line["quantity"], "isInStockAndAvailable": True,
                      "mrp": v["price"]["mrp"], "discountedFinalPrice": price})
    return {
        "selectedAddress": addr["id"],
        "selectedAddressDetails": {"id": addr["id"], "address": addr["addressLine"], "area": "Bengaluru",
                                   "name": addr["addressTag"], "mobile": addr["phoneNumber"]},
        "cartTotalAmount": f"{total:.2f}",
        "items": items,
        "billBreakdown": {"lineItems": [{"label": "Item total", "value": f"{total:.2f}"}],
                          "toPay": {"label": "To pay", "value": f"{total:.2f}"}},
        "cartAbsent": not items,
    }


@mcp.tool(structured_output=True)
def get_addresses(page: int = 1, pageSize: int = PAGE_SIZE, explicitAddressId: str | None = None,
                  selectedAddressId: str | None = None) -> dict[str, Any]:
    """List the user's saved delivery addresses. Use addresses[].id in cart calls."""
    addrs = CATALOGUE["addresses"]
    ids = [a["id"] for a in addrs]
    default = explicitAddressId if explicitAddressId in ids else selectedAddressId if selectedAddressId in ids else ids[0]
    return _ok({"addresses": addrs,
                "pagination": {"page": 1, "pageSize": pageSize, "total": len(addrs), "totalPages": 1, "hasMore": False},
                "resolution": {"defaultAddressId": default, "resolutionSource": "ranked_saved_address",
                               "needsUserClarification": False, "candidateAddressIds": ids}})


@mcp.tool(structured_output=True)
def search_products(query: str, addressId: str | None = None, offset: int = 0) -> dict[str, Any]:
    """Search Instamart products by name, category or brand. Each product has pack variations."""
    if not query.strip():
        return _err("query must be non-empty")
    hits = matching_products(query, CATALOGUE)
    page = hits[offset: offset + PAGE_SIZE]
    return _ok({"nextOffset": str(offset + PAGE_SIZE) if offset + PAGE_SIZE < len(hits) else "",
                "products": [_public(p) for p in page]})


@mcp.tool(structured_output=True)
def get_cart() -> dict[str, Any]:
    """Get the current Instamart cart with items and bill breakdown."""
    return _ok(_cart_view(_load_cart()))


@mcp.tool(structured_output=True)
def update_cart(items: list[dict], selectedAddressId: str | None = None) -> dict[str, Any]:
    """REPLACE the entire cart with `items` ([{spinId, skuId, quantity}]). Include existing items to keep them."""
    index = _by_spin()
    for it in items:
        if it.get("spinId") not in index:
            return _err(f"unknown spinId {it.get('spinId')}")
        if int(it.get("quantity", 0)) < 0:
            return _err("quantity must be >= 0")
    cart = {"addressId": selectedAddressId or _load_cart()["addressId"],
            "items": [{"spinId": it["spinId"], "quantity": int(it["quantity"])} for it in items if int(it["quantity"]) > 0]}
    CART_PATH.parent.mkdir(parents=True, exist_ok=True)
    CART_PATH.write_text(json.dumps(cart, indent=1))
    return _ok(_cart_view(cart))


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
