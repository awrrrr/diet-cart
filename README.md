# Diet-Aware Shopping Assistant

CSAEC510 Prompt Engineering coursework. Builds a diet profile (including rules read from a prescription), makes a budgeted meal plan, writes a grounded recipe, and — after you confirm — puts the ingredients into a Swiggy Instamart cart (real or local stand-in) via MCP.

Design: `docs/superpowers/specs/2026-11-20-diet-shopping-assistant-design.md` · Plan: `docs/superpowers/plans/2026-11-20-diet-shopping-assistant.md`

## Setup
```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # add an API key (OpenAI or Gemini) and optional LangFuse keys
```

## Data sources
- Nutrition: **Indian Food Composition Tables 2017** (ICMR–National Institute of Nutrition), via the open `nodef/ifct2017` dataset (`data/nutrition/source/`), converted by `scripts/build_nutrition_csv.py` (energy kJ→kcal, sodium g→mg). A dozen everyday items IFCT lacks (curd, honey, besan, oats, bread…) come from USDA FoodData Central / NIN values in `data/nutrition/source/supplement.csv`.
