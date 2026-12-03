"""Instamart over MCP — stand-in or real Swiggy server, same code. Responses are normalised into
our models here, so nothing else in the app depends on Swiggy's field names.

Safety: only ALLOWED_TOOLS can be called. Checkout/payment/order tools are unreachable from this app."""
import asyncio
import json
import os
import re

from langchain_mcp_adapters.client import MultiServerMCPClient

from core.models import CartLine, Product

ALLOWED_TOOLS = {"get_addresses", "search_products", "get_cart", "update_cart"}


def run_sync(coro):
    """Run a coroutine from sync code (Streamlit). Uses a fresh loop if one is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(1) as ex:
        return ex.submit(asyncio.run, coro).result()


def pack_grams(desc: str) -> float | None:
    m = re.match(r"\s*([\d.]+)\s*(kg|g|l|ml)\b", desc.lower())
    if not m:
        return None
    qty, unit = float(m.group(1)), m.group(2)
    return qty * 1000 if unit in ("kg", "l") else qty


def to_products(data: dict) -> list[Product]:
    out = []
    for p in data.get("products", []):
        for v in p.get("variations", []):
            out.append(Product(
                product_id=v["spinId"], sku_id=v.get("skuId", ""),
                name=v.get("displayName") or p.get("displayName", ""),
                pack=v.get("quantityDescription", ""), pack_grams=pack_grams(v.get("quantityDescription", "")),
                price_inr=float(v["price"].get("offerPrice") or v["price"].get("mrp")),
                in_stock=bool(v.get("isInStockAndAvailable", p.get("inStock", True))),
            ))
    return out


def to_cart_lines(data: dict) -> list[CartLine]:
    return [CartLine(product_id=i["spinId"], sku_id=i.get("skuId", ""), name=i.get("itemName", ""),
                     price_inr=float(i.get("discountedFinalPrice", i.get("mrp", 0))), quantity=int(i["quantity"]))
            for i in data.get("items", [])]


class InstamartError(RuntimeError):
    pass


async def is_healthy(url: str, timeout_s: float = 5) -> bool:
    """True only if an Instamart MCP server at `url` actually answers (not just listens)."""
    try:
        await InstamartClient(url, timeout_s=timeout_s).get_addresses()
        return True
    except Exception:
        return False


class InstamartClient:
    def __init__(self, url: str, auth=None, timeout_s: float = 30):
        self.url = url
        self.auth = auth
        self.timeout_s = timeout_s
        conn = {"url": url, "transport": "streamable_http", "timeout": timeout_s, "sse_read_timeout": timeout_s}
        if auth is not None:
            conn["auth"] = auth
        self._mcp = MultiServerMCPClient({"instamart": conn})

    @classmethod
    def from_env(cls) -> "InstamartClient":
        mode = os.getenv("INSTAMART_MODE", "standin")
        if mode == "real":
            from core.instamart_auth import get_oauth  # Task 14
            url = os.getenv("INSTAMART_URL", "https://mcp.swiggy.com/im")
            return cls(url, auth=get_oauth(url))
        return cls(os.getenv("STANDIN_URL", "http://127.0.0.1:8765/mcp"))

    def _check_tool(self, name: str) -> None:
        if name not in ALLOWED_TOOLS:
            raise PermissionError(f"tool '{name}' is not allowed from this app")

    async def _call(self, name: str, args: dict) -> dict:
        self._check_tool(name)
        try:
            result = await asyncio.wait_for(self._raw_call(name, args), timeout=self.timeout_s)
        except asyncio.TimeoutError:
            raise InstamartError(f"{name}: Instamart did not answer within {self.timeout_s:g}s") from None
        except InstamartError:
            raise
        except BaseException as e:  # connection refused, TaskGroup errors from the transport, etc.
            if isinstance(e, (KeyboardInterrupt, SystemExit)):
                raise
            raise InstamartError(f"{name}: couldn't reach Instamart at {self.url} ({type(e).__name__})") from e
        return self._unwrap(name, result)

    async def _raw_call(self, name: str, args: dict):
        async with self._mcp.session("instamart") as session:
            return await session.call_tool(name, args)

    @staticmethod
    def _unwrap(name: str, result) -> dict:
        payload = result.structuredContent
        if payload is None:
            payload = json.loads(result.content[0].text) if result.content else {}
        if result.isError or not payload.get("success", False):
            msg = (payload.get("error") or {}).get("message") or (result.content[0].text if result.content else "")
            raise InstamartError(f"{name} failed: {msg}")
        return payload["data"]

    async def get_addresses(self) -> list[dict]:
        data = await self._call("get_addresses", {})
        default = (data.get("resolution") or {}).get("defaultAddressId")
        addrs = [{"address_id": a["id"], "label": a.get("addressTag") or a.get("addressCategory") or a.get("addressLine", ""),
                  "line": a.get("addressLine", "")} for a in data.get("addresses", [])]
        addrs.sort(key=lambda a: a["address_id"] != default)  # default first
        return addrs

    async def search_products(self, address_id: str, query: str) -> list[Product]:
        return to_products(await self._call("search_products", {"query": query, "addressId": address_id}))

    async def get_cart(self, address_id: str) -> list[CartLine]:
        return to_cart_lines(await self._call("get_cart", {}))

    async def update_cart(self, address_id: str, lines: list[CartLine]) -> list[CartLine]:
        items = [{"spinId": l.product_id, "skuId": l.sku_id, "quantity": l.quantity} for l in lines]
        return to_cart_lines(await self._call("update_cart", {"items": items, "selectedAddressId": address_id}))
