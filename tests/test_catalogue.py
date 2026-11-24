import re

from core.prices import load_catalogue


def test_no_repeated_words_in_product_names():
    for p in load_catalogue()["products"]:
        for name in [p["displayName"]] + [v["displayName"] for v in p["variations"]]:
            assert not re.search(r"\b(\w+) \1\b", name, re.I), name
