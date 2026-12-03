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

## Run the app
```bash
.venv/bin/python scripts/build_nutrition_index.py     # once, needs the API key (embeddings)
.venv/bin/python scripts/seed_demo_log.py             # optional: demo progress data relative to today
.venv/bin/streamlit run app/Home.py
```
In stand-in mode (default) the app starts the local Instamart stand-in on port 8765 by itself. For real Instamart set `INSTAMART_MODE=real` (needs Swiggy Builders Club access; sign-in opens in your browser).

Scripted end-to-end run (stand-in, needs API key): `.venv/bin/python scripts/demo_run.py`

Health check before a demo (live AI, stops before writing to any cart): `.venv/bin/python scripts/check_pipeline.py [profile]`

Free-tier tip: set `LLM_FALLBACK_MODELS` in `.env` so an overloaded (503) or out-of-quota (429) model hands over to the next one. Gemini's free tier allows only ~20 requests/day for `gemini-3.5-flash`; one full demo uses about that many.

## Tests
```bash
.venv/bin/pytest            # offline: fake LLM + real stand-in server
.venv/bin/pytest -m llm     # a few live tests, need an API key
```

## Safety
The app never checks out or pays (those MCP tools are blocked), never replaces your existing cart (it merges), and never adds anything until you confirm. Prescription rules are enforced in code. Not medical advice.
