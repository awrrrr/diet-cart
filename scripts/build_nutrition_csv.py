"""Convert IFCT 2017 (NIN, via the open nodef/ifct2017 dataset) + a small USDA/NIN supplement into
data/nutrition/foods.csv with per-100g values: kcal, protein_g, carbs_g, fat_g, fibre_g, sugar_g, sodium_mg."""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent / "data" / "nutrition"

# Everyday grocery words -> IFCT food names (exact).
COMMON_ALIASES = {
    "Red gram, dal": "toor dal;tur dal;arhar dal;tuvar dal",
    "Bengal gram, dal": "chana dal",
    "Bengal gram, whole": "kala chana;chickpeas;chana",
    "Green gram, dal": "moong dal;mung dal;yellow moong dal",
    "Green gram, whole": "whole moong;green moong",
    "Black gram, dal": "urad dal",
    "Lentil, dal": "masoor dal;red lentils",
    "Wheat flour, atta": "atta;whole wheat flour;chapati flour",
    "Wheat flour, refined": "maida;refined flour;all purpose flour",
    "Wheat, semolina": "rava;sooji;suji;semolina",
    "Wheat, bulgur": "dalia;broken wheat",
    "Rice, flakes": "poha;flattened rice;aval",
    "Rice, puffed": "murmura;puffed rice",
    "Rice, raw, milled": "rice;white rice;sona masoori",
    "Rice, raw, brown": "brown rice",
    "Ragi": "finger millet;nachni",
    "Jowar": "sorghum",
    "Bajra": "pearl millet",
    "Ground nut": "peanut;peanuts;groundnut;moongphali",
    "Milk, whole, Cow": "milk;cow milk;full cream milk",
    "Paneer": "cottage cheese",
    "Ghee": "clarified butter",
    "Jaggery, cane": "jaggery;gur;gud",
    "Onion, big": "onion;pyaz",
    "Tomato, ripe, local": "tomato;tamatar",
    "Potato, brown skin, big": "potato;aloo",
    "Spinach": "palak",
    "Fenugreek leaves": "methi;methi leaves",
    "Ladies finger": "okra;bhindi",
    "Bottle gourd, elongate, pale green": "lauki;bottle gourd;doodhi",
    "Cauliflower": "gobi;phool gobi",
    "Cabbage, green": "cabbage;patta gobi",
    "Peas, fresh": "green peas;matar;peas",
    "Carrot, orange": "carrot;gajar",
    "Cucumber, green, short": "cucumber;kheera",
    "Capsicum, green": "capsicum;shimla mirch;green bell pepper",
    "Ginger, fresh": "ginger;adrak",
    "Garlic, big cloves": "garlic;lahsun",
    "Chillies, green-1": "green chilli;green chillies;hari mirch",
    "Coriander leaves": "coriander;dhania;cilantro",
    "Curry leaves": "kadi patta",
    "Cumin seeds": "jeera;cumin",
    "Mustard seeds": "rai;sarson seeds",
    "Turmeric powder": "haldi;turmeric",
    "Lemon, juice": "lemon;lime;nimbu",
    "Egg, poultry, whole, raw": "egg;eggs;anda",
    "Chicken, poultry, breast, skinless": "chicken breast;chicken",
    "Coconut, kernel, fresh": "coconut;fresh coconut;grated coconut",
    "Groundnut oil": "peanut oil;groundnut oil",
    "Sunflower oil": "sunflower oil;refined oil;cooking oil;oil",
    "Mustard oil": "sarson oil",
    "Banana, ripe, robusta": "banana;kela",
    "Apple, big": "apple;seb",
    "Button mushroom, fresh": "mushroom;mushrooms",
    "Soya bean, white": "soybean;soya beans",
    "Maize, tender, sweet": "sweet corn;corn",
}


def lang_aliases(lang: str) -> list[str]:
    """Pull English (E.) and Hindi (H.) names out of IFCT's multilingual name field."""
    out = []
    for seg in str(lang).split(";"):
        m = re.match(r"\s*((?:[A-Z][a-z]*\.,?\s*)+)(.*)", seg)
        if m and re.search(r"\b(E|H)\.", m.group(1)):
            out += [s.strip(" .") for s in m.group(2).split(",") if s.strip(" .")]
    return out


def energy_kcal(r) -> float:
    """IFCT energy is kJ. The open dataset leaves oils and fats at 0, so compute those from their macros."""
    if r["enerc"] > 0:
        return round(r["enerc"] / 4.184, 1)
    return round(4 * r["protcnt"] + 4 * r["choavldf"] + 9 * r["fatce"], 1)


def main() -> None:
    df = pd.read_csv(ROOT / "source" / "ifct2017_compositions.csv")
    rows = []
    for _, r in df.iterrows():
        rows.append({
            "name": r["name"], "category": r["grup"],
            "aliases": COMMON_ALIASES.get(r["name"], ""),                        # exact-match names
            "other_names": ";".join(dict.fromkeys(lang_aliases(r["lang"]))),    # embedding text only
            "kcal": energy_kcal(r),
            "protein_g": r["protcnt"], "carbs_g": r["choavldf"], "fat_g": r["fatce"],
            "fibre_g": r["fibtg"], "sugar_g": r["fsugar"],
            "sodium_mg": round(r["na"] * 1000, 1),         # IFCT sodium is g/100g
        })
    out = pd.concat([pd.DataFrame(rows), pd.read_csv(ROOT / "source" / "supplement.csv")], ignore_index=True)
    out = out.fillna({"aliases": "", "other_names": "", "sugar_g": 0, "sodium_mg": 0, "fibre_g": 0})
    out.to_csv(ROOT / "foods.csv", index=False)
    missing = [k for k in COMMON_ALIASES if k not in set(df["name"])]
    print(f"{len(out)} foods written; alias keys not found in IFCT: {missing}")


if __name__ == "__main__":
    main()
