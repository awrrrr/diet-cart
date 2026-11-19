"""Static price table built from the stand-in catalogue; used for plan cost estimates in both modes."""
import json
import re
from pathlib import Path

from core.models import IngredientAmount

CATALOGUE_PATH = Path(__file__).resolve().parent.parent / "standin_instamart" / "catalogue.json"
DEFAULT_PRICE_PER_G = 0.25


def load_catalogue(path=CATALOGUE_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _stem(tok: str) -> str:
    for suf in ("oes", "es", "s"):
        if tok.endswith(suf) and len(tok) > len(suf) + 2:
            return tok[: -len(suf)] + ("o" if suf == "oes" else "")
    return tok


def _tokens(text: str) -> set[str]:
    return {_stem(t) for t in re.findall(r"[a-z0-9]+", text.lower())}


def matching_products(query: str, catalogue: dict) -> list[dict]:
    """Products whose name/tags contain every query token (plural-insensitive)."""
    q = _tokens(query)
    if not q:
        return []
    hits = []
    for p in catalogue["products"]:
        hay = _tokens(f"{p['displayName']} {p.get('tags', '')}")
        if q <= hay:
            hits.append(p)
    return hits


def estimate_cost(ingredients: list[IngredientAmount], catalogue: dict) -> tuple[float, bool]:
    """(total rupees, any_estimated). Uses the cheapest per-gram pack among matching products."""
    total, estimated = 0.0, False
    for ing in ingredients:
        per_g = [v["price"]["offerPrice"] / v["grams"]
                 for p in matching_products(ing.name, catalogue) for v in p["variations"] if v.get("grams")]
        if per_g:
            total += min(per_g) * ing.grams
        else:
            total += DEFAULT_PRICE_PER_G * ing.grams
            estimated = True
    return round(total, 1), estimated
