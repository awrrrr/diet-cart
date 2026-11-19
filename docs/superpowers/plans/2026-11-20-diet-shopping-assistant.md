# Diet-Aware Shopping Assistant Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A local Streamlit app that builds a diet profile (including rules extracted from a prescription), generates a budgeted meal plan, produces a grounded recipe for a chosen meal, and, after the user confirms, adds its ingredients to a Swiggy Instamart cart (real or stand-in) through MCP.

**Architecture:** Shared Pydantic models (`core/models.py`) are the contract between two tracks. Track A ("brain") is LCEL chains for extraction, planning and recipes, plus a FAISS nutrition index and code checks. Track B ("hands") is a FastMCP stand-in for Instamart, an `InstamartClient` that normalises either server, a ReAct agent that *only proposes* a cart, and code that merges and pushes it after confirmation. The agent is never given `update_cart`, `checkout` or payment tools. Every LLM call carries a LangFuse callback.

**Tech Stack:** Python 3.11+, Streamlit, LangChain ≥1.0 (`init_chat_model`, `init_embeddings`, `create_agent`), LangGraph `InMemorySaver`, `langchain-community` FAISS + `faiss-cpu`, `langchain-mcp-adapters`, `mcp` (FastMCP + OAuth client), Langfuse ≥3, pypdf, pandas, pytest.

**Spec:** `docs/superpowers/specs/2026-11-20-diet-shopping-assistant-design.md`

## Global Constraints

- Due **Fri 2026-11-27**. Order of tasks follows spec §8. If time runs short, cut in this order: Task 14 (real Instamart) → photo upload in Task 6 → notebook in Task 15 → USDA fallback in Task 3 → extra measurements in Task 13.
- Never cut: profile, prescription extraction, plan, recipe, agent-proposed cart with confirmation, LangFuse tracing.
- The app **never** calls `checkout`, `confirm_order`, `get_payment_options` or `check_payment_status`. `update_cart` is called only by `core/cart.py::push_cart`, and only from the Confirm button.
- `update_cart` replaces the whole cart, so we always `get_cart` first and merge.
- The Instamart minimum order is ₹99. Below that, show a warning. Do not block.
- `INSTAMART_MODE=real|standin` (default `standin`). The agent code is identical in both modes.
- LLM provider via env `LLM_MODEL` (default `openai:gpt-4o-mini`), embeddings via `EMBED_MODEL` (default `openai:text-embedding-3-small`). Both go through `init_chat_model` / `init_embeddings`.
- Every plan and recipe page shows: "This is not medical advice. Follow your doctor or dietitian; prescription rules always win."
- Hard prescription rules are never relaxed by the app. Plan macros are labelled "estimate". Recipe macros come from the nutrition dataset, and unmatched ingredients are listed as estimates.
- Demo profile and prescription are fictional.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Agent proposes a product ID that never appeared in a search result** (a hallucinated product). It must be dropped and its ingredient listed as unmatched. Test in Task 10.
2. **The existing cart already contains a product the agent proposes.** Quantities are summed, other existing lines are kept, nothing is replaced. Test in Task 5.
3. **Search finds nothing for an ingredient** (e.g. "hing"). The ingredient shows under "not found", and the rest of the cart is still proposable. Test in Task 10.
4. **An extracted rule's `source_quote` is not actually in the report text.** The rule is kept but marked `verified=False` and highlighted for the user to confirm. It is never silently dropped and never silently trusted. Test in Task 6.
5. **Exclusion matching on real ingredient names:** case, plurals, and category words ("Paneer", "low-fat milk" vs exclude `dairy`; "jaggery" vs exclude `added_sugar`). Test in Task 7.

---

## File Structure

```
requirements.txt, pytest.ini, .env.example, .gitignore, README.md
core/
  models.py          all shared Pydantic schemas (Task 1)
  llm.py             get_llm, get_embeddings, run_config (LangFuse) (Task 1)
  prompts.py         load_prompt_text(name) (Task 1)
  store.py           JSON persistence under data/ (Task 2)
  targets.py         kcal_target (Task 2)
  nutrition.py       NutritionIndex, compute_nutrition (Task 3)
  prices.py          load_catalogue, estimate_cost (Task 4)
  instamart.py       InstamartClient (stand-in or real), run_sync (Task 5)
  cart.py            merge_cart, cart_total, below_minimum, push_cart (Task 5)
  extraction.py      report_to_text, chunk_text, extract_constraints, merge_constraints, verify_quotes (Task 6)
  checks.py          CATEGORY_TERMS, find_exclusions, check_recipe, check_plan (Task 7)
  planner.py         generate_plan (Task 8)
  recipes.py         generate_recipe (Task 9)
  shopping_agent.py  propose_cart, filter_proposal (Task 10)
  progress.py        upsert_weight, upsert_checkin, current_streak (Task 13)
  instamart_auth.py  OAuth provider for real mode (Task 14)
prompts/             extraction.md, planner.md, plan_examples.json, recipe.md, shopper.md
standin_instamart/   server.py, catalogue.json (Task 4)
app/                 Home.py, pages/1_Profile.py, 2_Plan.py, 3_Cook_and_Cart.py, 4_Progress.py
data/                nutrition/foods.csv, nutrition/faiss/, profiles/, plans/, logs/, reports/, standin_cart.json
scripts/             build_nutrition_index.py, demo_run.py
notebooks/           prompt_comparison.ipynb (Task 15)
tests/               one test file per core module
```

The spec listed pages directly under `app/`. Streamlit multipage requires `app/pages/`, so they live there. The spec's `profile.py` is split into `models.py` + `store.py` because the models are shared by both tracks.

---

### Task 1: Skeleton, shared models, LLM + LangFuse config (both, day 1 morning, do together)

**Files:**
- Create: `requirements.txt`, `pytest.ini`, `.env.example`, `.gitignore`, `README.md`, `core/__init__.py`, `core/models.py`, `core/llm.py`, `core/prompts.py`, `tests/test_models.py`, `tests/test_llm.py`

**Interfaces:**
- Produces: every model below (exact names), `get_llm(temperature: float = 0.2) -> BaseChatModel`, `get_embeddings() -> Embeddings`, `run_config(run_name: str, session_id: str | None = None) -> dict`, `load_prompt_text(name: str) -> str`.

- [ ] **Step 1: `git init`, create `.gitignore`** (ignore `.env`, `data/nutrition/faiss/`, `data/standin_cart.json`, `data/profiles/*` except `demo.json`, `__pycache__`, `.venv`).

- [ ] **Step 2: `requirements.txt`**: `streamlit langchain>=1.0 langchain-openai langchain-google-genai langchain-community langgraph langchain-mcp-adapters mcp faiss-cpu langfuse>=3 pypdf pandas python-dotenv pytest pytest-asyncio`. `pytest.ini`: `pythonpath = .`, `asyncio_mode = auto`, and marker `llm: needs a real API key` (deselected by default with `addopts = -m "not llm"`).

- [ ] **Step 3: `.env.example`**: `LLM_MODEL=openai:gpt-4o-mini`, `EMBED_MODEL=openai:text-embedding-3-small`, `OPENAI_API_KEY=`, `GOOGLE_API_KEY=`, `LANGFUSE_PUBLIC_KEY=`, `LANGFUSE_SECRET_KEY=`, `LANGFUSE_HOST=https://cloud.langfuse.com`, `INSTAMART_MODE=standin`, `STANDIN_URL=http://127.0.0.1:8765/mcp`, `INSTAMART_URL=https://mcp.swiggy.com/im`.

- [ ] **Step 4: Write `core/models.py`** with these exact schemas. They are the contract between tracks, so they are given in full:

```python
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field

Nutrient = Literal["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]

class HardRule(BaseModel):
    kind: Literal["exclude", "nutrient_limit"]
    items: list[str] = []              # exclude: ingredient names or CATEGORY_TERMS keys
    nutrient: Nutrient | None = None   # nutrient_limit only
    op: Literal["<=", ">="] | None = None
    value: float | None = None
    scope: Literal["meal", "day"] | None = None
    source_quote: str
    verified: bool = True              # False when quote not found in report text

class SoftPref(BaseModel):
    text: str
    source_quote: str = ""

class Constraints(BaseModel):
    hard: list[HardRule] = []
    soft: list[SoftPref] = []
    notes: list[str] = []
    kcal_target_from_report: int | None = None

class Habits(BaseModel):
    alcohol: Literal["none", "occasional", "regular"] = "none"
    smoking: bool = False
    exercise_days_per_week: int = Field(0, ge=0, le=7)
    eats_out_per_week: int = Field(0, ge=0)
    social_notes: str = ""

class MealSlot(BaseModel):
    name: str          # "Breakfast"
    time: str          # "08:00"

class Profile(BaseModel):
    name: str
    age: int
    sex: Literal["male", "female"]
    height_cm: float
    weight_kg: float
    goal_type: Literal["medical", "fitness"]
    weight_goal: Literal["lose", "maintain", "gain"] = "maintain"
    target_weight_kg: float | None = None
    goals_text: str = ""
    diet_type: Literal["veg", "egg", "nonveg"] = "veg"
    cuisines: list[str] = []
    dislikes: list[str] = []
    allergies: list[str] = []
    habits: Habits = Habits()
    meal_slots: list[MealSlot]
    budget_per_day_inr: float
    constraints: Constraints = Constraints()
    kcal_target_override: int | None = None
    report_files: list[str] = []

class IngredientAmount(BaseModel):
    name: str
    grams: float

class PlannedMeal(BaseModel):
    slot: str
    time: str
    name: str
    description: str
    key_ingredients: list[IngredientAmount]
    est_kcal: float
    est_protein_g: float
    est_carbs_g: float
    est_fat_g: float
    est_cost_inr: float = 0.0          # filled by code (prices.estimate_cost)
    cost_is_estimate: bool = False     # filled by code

class DayPlan(BaseModel):
    day: int
    meals: list[PlannedMeal]

class MealPlan(BaseModel):
    days: list[DayPlan]
    notes: str = ""

class RecipeIngredient(BaseModel):
    name: str
    grams: float
    display_qty: str                   # "1 cup", "2 medium"

class NutritionTotals(BaseModel):
    kcal: float = 0; protein_g: float = 0; carbs_g: float = 0; fat_g: float = 0
    fibre_g: float = 0; sugar_g: float = 0; sodium_mg: float = 0
    estimated_items: list[str] = []    # ingredients not found in dataset

class Recipe(BaseModel):
    meal_name: str
    servings: int = 1
    ingredients: list[RecipeIngredient]
    steps: list[str]
    nutrition: NutritionTotals | None = None   # filled by code (nutrition.compute_nutrition)

class Product(BaseModel):              # normalised search result
    product_id: str
    name: str
    pack: str                          # "500 g"
    pack_grams: float | None = None
    price_inr: float
    in_stock: bool = True

class CartLine(BaseModel):
    product_id: str
    name: str
    price_inr: float
    quantity: int

class ProposedItem(BaseModel):
    product_id: str
    name: str
    pack: str
    price_inr: float
    quantity: int
    for_ingredient: str
    reason: str

class ProposedCart(BaseModel):
    items: list[ProposedItem]
    unmatched_ingredients: list[str] = []
    warnings: list[str] = []

class WeightEntry(BaseModel):
    day: date
    weight_kg: float
    waist_cm: float | None = None

class Checkin(BaseModel):
    day: date
    status: Literal["yes", "partly", "no"]

class ProgressLog(BaseModel):
    weights: list[WeightEntry] = []
    checkins: list[Checkin] = []
```

- [ ] **Step 5: Write `tests/test_models.py`**: `test_profile_roundtrip_json` builds a `Profile` with one `HardRule(kind="exclude", items=["dairy"], source_quote="avoid dairy")` and asserts `Profile.model_validate_json(p.model_dump_json()) == p`.

- [ ] **Step 6: Implement `core/llm.py`**:
  - `get_llm(temperature: float = 0.2)` → `init_chat_model(os.getenv("LLM_MODEL", "openai:gpt-4o-mini"), temperature=temperature)`.
  - `get_embeddings()` → `init_embeddings(os.getenv("EMBED_MODEL", ...))`.
  - `run_config(run_name, session_id=None)` returns `{"run_name": run_name, "callbacks": [CallbackHandler()] if LANGFUSE_PUBLIC_KEY set else [], "metadata": {"langfuse_session_id": session_id} if session_id else {}}`.

  Call `load_dotenv()` at import.

- [ ] **Step 7: Write `tests/test_llm.py::test_run_config_without_langfuse_keys`**: monkeypatch-delete the Langfuse env vars, then assert `run_config("x")["callbacks"] == []` and `run_config("x")["run_name"] == "x"`.

- [ ] **Step 8: Implement `core/prompts.py::load_prompt_text(name)`**, which reads `prompts/{name}`. Test `test_load_prompt_text` with a tmp file via monkeypatched `PROMPTS_DIR`.

- [ ] **Step 9: Run `pytest -v`.** Expected: 3 passed.

- [ ] **Step 10: Commit** `chore: project skeleton, shared models, llm config`.

---

### Task 2: Persistence, demo profile, calorie target (A)

**Files:**
- Create: `core/store.py`, `core/targets.py`, `data/profiles/demo.json`, `data/reports/demo_prescription.pdf`, `scripts/make_demo_prescription.py`, `tests/test_store.py`, `tests/test_targets.py`

**Interfaces:**
- Consumes: `Profile`, `MealPlan`, `ProgressLog` from Task 1.
- Produces: `DATA_DIR: Path`, `save_profile(p: Profile) -> None`, `load_profile(name: str) -> Profile`, `list_profiles() -> list[str]`, `save_plan(profile_name: str, plan: MealPlan) -> None`, `load_plan(profile_name: str) -> MealPlan | None`, `load_log(profile_name: str) -> ProgressLog`, `save_log(profile_name: str, log: ProgressLog) -> None`, `kcal_target(p: Profile) -> int`.

- [ ] **Step 1: Failing tests `tests/test_store.py`** (monkeypatch `core.store.DATA_DIR` to `tmp_path`): `test_profile_save_load`, `test_list_profiles` (returns `["demo"]` after saving a profile named "demo"), `test_load_plan_missing_returns_none`, `test_load_log_missing_returns_empty` (`== ProgressLog()`).

- [ ] **Step 2: Implement `core/store.py`.** Files are `profiles/{slug}.json`, `plans/{slug}.json` and `logs/{slug}.json`, where slug is the lowercase name with spaces → `_`.

- [ ] **Step 3: Failing tests `tests/test_targets.py`**:
  - `test_mifflin_male_maintain`: male, 30 y, 175 cm, 80 kg, `exercise_days_per_week=3`, maintain → BMR = 10·80 + 6.25·175 − 5·30 + 5 = 1748.75; × 1.55 = 2710.6 → `2710`.
  - `test_female_lose`: female, 32 y, 160 cm, 70 kg, 0 days, lose → (700 + 1000 − 160 − 161) = 1379 × 1.2 = 1654.8 − 500 = 1154.8 → floor → `1200`.
  - `test_report_target_wins`: `constraints.kcal_target_from_report=1600` → `1600`.
  - `test_override_wins_over_report`: override 1800 and report 1600 → `1800`.

- [ ] **Step 4: Implement `kcal_target`.** Priority is override > report > formula. Mifflin-St Jeor (male +5, female −161). Activity factors by `exercise_days_per_week`: 0 → 1.2, 1–2 → 1.375, 3–4 → 1.55, 5–6 → 1.725, 7 → 1.9. Goal: lose −500, gain +300. Floor 1200. Round down to a multiple of 10.

- [ ] **Step 5: Run `pytest tests/test_store.py tests/test_targets.py -v`.** Expected: all pass.

- [ ] **Step 6: Write `data/profiles/demo.json`** (fictional):
  - "Ananya Rao", 32, female, 160 cm, 72 kg, medical, lose, target 64 kg;
  - goals: "Type 2 diabetes diagnosed 2026; HbA1c 7.4; manage sugar and lose weight";
  - veg, cuisines South Indian + North Indian, dislikes karela, no allergies;
  - habits: occasional alcohol, non-smoker, 2 exercise days, eats out 2/week, "family functions most weekends";
  - meal slots: Breakfast 08:00, Lunch 13:00, Snack 17:00, Dinner 20:30;
  - budget ₹300/day;
  - constraints empty (filled by extraction at the demo).

- [ ] **Step 7: Write `scripts/make_demo_prescription.py`** (reportlab or fpdf2; add the chosen one to requirements). It generates a one-page fictional prescription PDF containing these exact lines, which extraction will be expected to find:
  - "Avoid added sugar, sweets, jaggery and honey."
  - "Limit carbohydrates to 45 g per meal."
  - "Prefer whole grains, millets and high-fibre vegetables."
  - "Target 1400 kcal/day."
  - "Avoid fruit juices."

  Run it, then commit the PDF.

- [ ] **Step 8: Commit** `feat: JSON store, calorie target, demo profile and prescription`.

---

### Task 3: Nutrition dataset, FAISS index, grounded nutrition (A)

**Files:**
- Create: `data/nutrition/foods.csv`, `scripts/build_nutrition_index.py`, `core/nutrition.py`, `tests/test_nutrition.py`

**Interfaces:**
- Consumes: `RecipeIngredient`, `NutritionTotals`, `get_embeddings()`.
- Produces: `FoodRecord(BaseModel)` (`name: str, category: str` plus the 7 `Nutrient` fields per 100 g), `NutritionIndex.from_csv(path, embeddings) -> NutritionIndex`, `.save(dir)`, `NutritionIndex.load(dir, embeddings)`, `.lookup(name: str, min_score: float = 0.75) -> FoodRecord | None`, `.search(query: str, k: int = 40) -> list[FoodRecord]`, `compute_nutrition(ingredients: list[RecipeIngredient], index: NutritionIndex) -> NutritionTotals`.

- [ ] **Step 1: Build `data/nutrition/foods.csv`** with columns `name,category,kcal,protein_g,carbs_g,fat_g,fibre_g,sugar_g,sodium_mg` (per 100 g, raw). The source is IFCT 2017: try the open `ifct2017` dataset (GitHub/npm `nodef/ifct2017`). If that can't be used within an hour, hand-enter around 150 common items from IFCT tables. Cover the grains, millets, dals, vegetables, dairy, oils, spices and fruits a South/North Indian veg + egg plan needs. Use common English names, with the Hindi name in brackets where useful ("Bottle gourd (lauki)"). A USDA fallback is cut-order item 4: append rows with `category` prefixed `usda:` only if time allows.

- [ ] **Step 2: Failing tests `tests/test_nutrition.py`.** Use a 3-row fixture CSV (`Paneer`, `Rice, raw, milled`, `Toor dal`) and `DeterministicFakeEmbedding(size=64)` from `langchain_core.embeddings`:
  - `test_lookup_exact_name_case_insensitive`: `lookup("paneer").name == "Paneer"`.
  - `test_lookup_returns_none_below_threshold`: `lookup("zzzz", min_score=1.01) is None`.
  - `test_compute_nutrition_scales_per_100g`: 200 g of a food with kcal=100 → `kcal == 200`.
  - `test_compute_nutrition_marks_unmatched`: the unknown ingredient "unobtainium" (with `min_score` forced so it fails) appears in `estimated_items` and adds 0.
  - `test_save_load_roundtrip(tmp_path)`.

- [ ] **Step 3: Implement `core/nutrition.py`.** `lookup` first tries a normalised exact match: lowercase, strip, remove a trailing "s", and also match the part before " (". If that fails it takes the FAISS top-1 via `similarity_search_with_relevance_scores`, and accepts it only if score ≥ `min_score`. Store each record's fields in document metadata.

- [ ] **Step 4: Run `pytest tests/test_nutrition.py -v`.** Expected: 5 passed.

- [ ] **Step 5: `scripts/build_nutrition_index.py`** builds from `data/nutrition/foods.csv` into `data/nutrition/faiss/` with real embeddings. Run it once with a key and check that `lookup("moong dal")` returns a sensible row.

- [ ] **Step 6: Commit** `feat: nutrition dataset, FAISS lookup, grounded nutrition totals`.

---

### Task 4: Stand-in Instamart MCP server + price table (B)

**Files:**
- Create: `standin_instamart/__init__.py`, `standin_instamart/catalogue.json`, `standin_instamart/server.py`, `core/prices.py`, `tests/test_standin.py`, `tests/test_prices.py`

**Interfaces:**
- Produces:
  - the MCP server on `127.0.0.1:8765/mcp` (streamable-http), started with `python -m standin_instamart.server`, with tools `get_addresses`, `search_products`, `get_cart`, `update_cart`;
  - `load_catalogue(path=...) -> list[dict]`;
  - `estimate_cost(ingredients: list[IngredientAmount], catalogue: list[dict]) -> tuple[float, bool]` (cost, any_estimated).

- [ ] **Step 1: Mirror the real schemas.** Open `https://mcp.swiggy.com/builders/docs/reference/instamart/` pages for `get_addresses`, `search_products`, `get_cart` and `update_cart`. Copy their **argument names** and **response field names** into a short table at the top of `standin_instamart/server.py` as a comment. Known facts: `update_cart` takes `selectedAddressId` and `items`, and replaces the whole cart. If the pages are unreachable, use `get_addresses()`, `search_products(addressId, query)`, `get_cart(addressId)` and `update_cart(selectedAddressId, items: [{productId, quantity}])`, and note that Task 5's normaliser absorbs any difference.

- [ ] **Step 2: Write `catalogue.json`**: about 150 items, each `{product_id, name, brand, pack, pack_grams, price_inr, category, tags}`. Use realistic Bangalore Instamart prices. Include near-duplicates that test judgement: "Sugar-free" vs regular biscuits, "Toor dal 500 g" vs "1 kg", jaggery, honey, and fruit juice (so a diabetic proposal has something to avoid). Include one address: `{"addressId": "addr_home", "label": "Home", "area": "Mathikere, Bengaluru"}`.

- [ ] **Step 3: Failing tests `tests/test_standin.py`.** Call the tool functions directly as plain Python functions, not through MCP:
  - `test_search_matches_name_tokens`: `search_products("addr_home", "toor dal")` returns ≥2 items, all with "toor" in the name.
  - `test_search_no_match_returns_empty`.
  - `test_update_cart_replaces_whole_cart`: update with A, then update with B → `get_cart` has only B.
  - `test_cart_persists_to_file(tmp_path)`.

- [ ] **Step 4: Implement `server.py`** with `FastMCP("instamart-standin")`. Search is case-insensitive and token-based (all query tokens must appear in name or tags), with in-stock items first and at most 10 results. The cart lives in `data/standin_cart.json` (path overridable for tests). `update_cart` validates product IDs (unknown → error) and returns the new cart with `total_inr`. `__main__` runs `mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)`. **Do not** implement checkout tools.

- [ ] **Step 5: Failing tests `tests/test_prices.py`**:
  - `test_estimate_cost_per_gram`: catalogue item 1000 g at ₹160 and ingredient 250 g → `(40.0, False)`.
  - `test_estimate_cost_unmatched_uses_default`: an unknown 100 g ingredient → `(25.0, True)` (default ₹0.25/g).

- [ ] **Step 6: Implement `core/prices.py`.** Match ingredient → catalogue item by normalised name with `difflib.get_close_matches(cutoff=0.6)` over names. Among matches, take the cheapest per-gram. `DEFAULT_PRICE_PER_G = 0.25`.

- [ ] **Step 7: Run `pytest tests/test_standin.py tests/test_prices.py -v`.** Expected: all pass. Then start the server manually and confirm it lists 4 tools (e.g. with `npx @modelcontextprotocol/inspector`).

- [ ] **Step 8: Commit** `feat: stand-in Instamart MCP server and price table`.

---

### Task 5: InstamartClient + cart merge (B)

**Files:**
- Create: `core/instamart.py`, `core/cart.py`, `tests/test_cart.py`, `tests/test_instamart_standin.py`

**Interfaces:**
- Consumes: `Product`, `CartLine`, `ProposedItem`; stand-in from Task 4.
- Produces:
  - `run_sync(coro)`;
  - `class InstamartClient`, built with `InstamartClient.from_env()`, with async methods:
    - `get_addresses() -> list[dict]` (each has `address_id`, `label`)
    - `search_products(address_id: str, query: str) -> list[Product]`
    - `get_cart(address_id: str) -> list[CartLine]`
    - `update_cart(address_id: str, lines: list[CartLine]) -> list[CartLine]`
  - `cart.py`:
    - `merge_cart(existing: list[CartLine], proposed: list[ProposedItem]) -> list[CartLine]`
    - `cart_total(lines: list[CartLine]) -> float`
    - `below_minimum(lines, minimum: float = 99.0) -> bool`
    - `async push_cart(client, address_id, existing, proposed) -> list[CartLine]`

- [ ] **Step 1: Failing tests `tests/test_cart.py`**:
  - `test_merge_keeps_existing_lines`: existing [X×1], proposed [Y×2] → [X×1, Y×2].
  - `test_merge_sums_same_product` *(Review Focus 2)*: existing [X×1], proposed [X×2] → [X×3], with exactly one X line.
  - `test_merge_empty_existing`.
  - `test_cart_total`: [₹40×2, ₹15×1] → `95.0`.
  - `test_below_minimum`: 95 → True; 99 → False.

- [ ] **Step 2: Implement `core/cart.py`.** `push_cart` = `merge_cart` → `client.update_cart`. It is the **only** caller of `update_cart` anywhere in the codebase.

- [ ] **Step 3: Implement `core/instamart.py`.** It uses `MultiServerMCPClient({"instamart": {"url": ..., "transport": "streamable_http", "auth": <httpx.Auth or None>}})` and calls tools through a session (`client.session("instamart")` + `session.call_tool`). It parses JSON content into our models. All response-shape differences between stand-in and real live in the private `_to_product`, `_to_cart_line` and `_to_address` functions. In `from_env()`, `standin` → `STANDIN_URL` with no auth, and `real` → `INSTAMART_URL` with auth from Task 14 (until then, raise `NotImplementedError("real mode: see Task 14")`). The client holds an `ALLOWED_TOOLS = {"get_addresses", "search_products", "get_cart", "update_cart"}` set and raises if anything else is called.

- [ ] **Step 4: Integration test `tests/test_instamart_standin.py`.** A fixture starts `python -m standin_instamart.server` in a subprocess (temp cart file via env `STANDIN_CART_PATH`) and waits for the port. Tests: `test_search_returns_products`, `test_push_cart_merges_with_existing` (seed cart with 1 item, push 1 different item, `get_cart` has both).

- [ ] **Step 5: Run `pytest tests/test_cart.py tests/test_instamart_standin.py -v`.** Expected: all pass.

- [ ] **Step 6: Commit** `feat: Instamart client with stand-in mode and safe cart merge`.

---

### Task 6: Report → constraints extraction (A)

**Files:**
- Create: `core/extraction.py`, `prompts/extraction.md`, `tests/test_extraction.py`

**Interfaces:**
- Consumes: `Constraints`, `HardRule`, `get_llm`, `run_config`, `load_prompt_text`, `CATEGORY_TERMS` keys (Task 7 defines them; the prompt lists the same keys: `dairy`, `added_sugar`, `fruit_juice`, `refined_flour`, `fried`, `high_fibre`, `red_meat`, `alcohol`, `gluten`).
- Produces: `report_to_text(data: bytes, filename: str) -> str`, `chunk_text(text: str, size: int = 2000, overlap: int = 200) -> list[str]`, `extract_constraints(text: str, llm=None, session_id: str | None = None) -> Constraints`, `merge_constraints(parts: list[Constraints]) -> Constraints`, `verify_quotes(c: Constraints, source_text: str) -> Constraints`.

- [ ] **Step 1: Failing tests `tests/test_extraction.py`**:
  - `test_report_to_text_pdf`: on `data/reports/demo_prescription.pdf`, the result contains "45 g per meal".
  - `test_chunk_text_overlap`: 5000 chars → 3 chunks, each ≤ 2000.
  - `test_merge_keeps_stricter_limit`: carbs ≤ 60/meal and carbs ≤ 45/meal → one rule with value 45. For `>=` rules, the larger value wins.
  - `test_merge_unions_exclusions`: `["dairy"]` + `["added_sugar","dairy"]` → items `{"dairy","added_sugar"}` in one exclude rule per source quote (dedupe on identical item sets).
  - `test_verify_quotes_flags_missing` *(Review Focus 4)*: a rule with `source_quote="no rice ever"` against text lacking it → still present, `verified is False`. A rule whose quote appears with different whitespace/case → `verified is True`.
  - `@pytest.mark.llm test_extract_demo_prescription`: against the demo PDF, the result has an exclude rule containing `added_sugar`, a `nutrient_limit` carbs_g ≤ 45 scope meal, and `kcal_target_from_report == 1400`.

- [ ] **Step 2: Write `prompts/extraction.md`.** This is the role prompt: "clinical dietitian's assistant who transcribes, never advises". It needs:
  - the five principles applied (direction, the output schema described in words, two short worked examples, "if unsure put it in notes", one task only);
  - the category keys list above;
  - an instruction that every rule must carry a verbatim `source_quote`;
  - an instruction that rules are never invented or relaxed.

- [ ] **Step 3: Implement.**
  - `report_to_text`: pypdf for `.pdf`. For `.png/.jpg/.jpeg`, send the image as a base64 `image_url` content block to `get_llm()` with "transcribe this medical document verbatim" (cut-order item 2: if cut, raise `ValueError("PDF only")`).
  - `extract_constraints`: chunk → `ChatPromptTemplate` + `llm.with_structured_output(Constraints)` over chunks with `.batch(..., config=run_config("extract_constraints", session_id))` → `merge_constraints` → `verify_quotes`.
  - `verify_quotes`: compare lowercased, whitespace-collapsed quote ⊂ text.

- [ ] **Step 4: Run `pytest tests/test_extraction.py -v`,** then `pytest -m llm tests/test_extraction.py -v` with a key. Expected: all pass.

- [ ] **Step 5: Commit** `feat: prescription extraction with chunking and quote verification`.

---

### Task 7: Rule checks (A)

**Files:**
- Create: `core/checks.py`, `tests/test_checks.py`

**Interfaces:**
- Consumes: `Constraints`, `Recipe`, `MealPlan`, `Profile`, `kcal_target`.
- Produces: `CATEGORY_TERMS: dict[str, list[str]]`, `find_exclusions(ingredient_names: list[str], c: Constraints) -> list[str]` (human-readable violations), `check_recipe(recipe: Recipe, c: Constraints) -> list[str]`, `check_plan(plan: MealPlan, profile: Profile) -> list[str]`.

- [ ] **Step 1: Define `CATEGORY_TERMS`** in `core/checks.py`:
  - `dairy`: milk, paneer, curd, yogurt, dahi, cheese, butter, ghee, cream, khoa
  - `added_sugar`: sugar, jaggery, gur, honey, syrup, sweetened, candy, mithai
  - `fruit_juice`: juice
  - `refined_flour`: maida, refined flour, white bread
  - `fried`: fried, pakora, bhaji, puri, samosa
  - `high_fibre`: bran, whole wheat, rajma, chana, broccoli, cabbage, peas, millet
  - `red_meat`: mutton, beef, pork, lamb
  - `alcohol`: wine, beer, rum, whisky
  - `gluten`: wheat, atta, maida, rava, sooji, barley

  The ingredient is a *substring* match after lowercasing, with a trailing "s"/"es" stripped from both sides.

- [ ] **Step 2: Failing tests `tests/test_checks.py`** *(Review Focus 5)*:
  - `test_category_dairy_matches_paneer_and_low_fat_milk`: `find_exclusions(["Paneer", "Low-fat Milk", "Rice"], exclude dairy)` → 2 violations naming Paneer and Low-fat Milk.
  - `test_category_added_sugar_matches_jaggery`.
  - `test_plain_item_exclusion_plural`: exclude `["tomato"]` vs ingredient "Tomatoes" → 1 violation.
  - `test_no_false_positive_on_rice`: exclude dairy vs `["Rice","Toor dal"]` → `[]`.
  - `test_check_recipe_meal_nutrient_limit`: recipe nutrition carbs 60, rule carbs ≤ 45/meal → 1 violation mentioning "carbs_g".
  - `test_check_recipe_without_nutrition_raises`: `recipe.nutrition is None` → `ValueError`.
  - `test_check_plan_day_kcal_out_of_range`: target 1400 and a day totalling 1700 → a violation (tolerance ±10%).
  - `test_check_plan_over_budget`: day cost 350 vs budget 300 → a violation.
  - `test_check_plan_ignores_nutrient_limits`: per spec, plans are checked on exclusions, kcal and budget only.

- [ ] **Step 3: Implement.** Violation strings are short and user-readable, for example `"Day 2 Lunch: 'Paneer tikka' contains paneer (excluded: dairy)"`. `check_recipe` checks exclusions on ingredient names, then `nutrient_limit` rules with `scope="meal"` against `recipe.nutrition`. `check_plan` checks exclusions on `key_ingredients`, day kcal within ±10% of `kcal_target(profile)`, and day cost ≤ `budget_per_day_inr`.

- [ ] **Step 4: Run `pytest tests/test_checks.py -v`.** Expected: 9 passed.

- [ ] **Step 5: Commit** `feat: code checks for prescription rules, calories and budget`.

---

### Task 8: Planner chain (A)

**Files:**
- Create: `core/planner.py`, `prompts/planner.md`, `prompts/plan_examples.json`, `tests/test_planner.py`

**Interfaces:**
- Consumes: `Profile`, `MealPlan`, `kcal_target`, `NutritionIndex.search`, `load_catalogue`, `estimate_cost`, `check_plan`, `get_llm`, `run_config`.
- Produces: `generate_plan(profile: Profile, index: NutritionIndex, catalogue: list[dict], days: int = 7, llm=None, session_id: str | None = None) -> tuple[MealPlan, list[str]]` (plan, remaining violations); `apply_costs(plan: MealPlan, catalogue) -> MealPlan`.

- [ ] **Step 1: Failing tests `tests/test_planner.py`.** Use a fake LLM: a tiny class whose `with_structured_output()` returns a `RunnableLambda` yielding queued `MealPlan` objects.
  - `test_apply_costs_fills_cost_and_flag`.
  - `test_generate_plan_revises_once_on_violation`: the first fake plan breaks budget, the second is fine → returns the second, `[]`, and the fake was called twice.
  - `test_generate_plan_returns_violations_after_second_failure`: two bad plans → returns the 2nd plan plus a non-empty violations list (called exactly twice, never three times).
  - `@pytest.mark.llm test_generate_plan_demo`: demo profile with extracted constraints, 2 days → `check_plan` returns `[]`, or only kcal warnings within 15%.

- [ ] **Step 2: Write `prompts/planner.md`** (dietitian role; inputs: profile summary, hard rules, soft prefs, kcal target, budget, meal slots, candidate foods list; output: `MealPlan`; "macros are estimates"; "never use excluded items") and `prompts/plan_examples.json` (3 short few-shot examples of single `PlannedMeal` entries, one per goal type), loaded with `FewShotChatMessagePromptTemplate`.

- [ ] **Step 3: Implement `generate_plan`.**
  1. Retrieve candidate foods with `index.search(f"{diet_type} {', '.join(cuisines)} {goals_text}", k=40)`, removing any that `find_exclusions` flags.
  2. Prompt | `llm.with_structured_output(MealPlan)` with `run_config("generate_plan", session_id)`.
  3. `apply_costs`, then `check_plan`.
  4. If there are violations, re-invoke once with the violations appended as "Fix these problems:".

- [ ] **Step 4: Run `pytest tests/test_planner.py -v`.** Expected: 3 passed (plus the llm test when run with `-m llm`).

- [ ] **Step 5: Commit** `feat: LCEL meal planner with few-shot prompt and one revision pass`.

---

### Task 9: Recipe chain (A)

**Files:**
- Create: `core/recipes.py`, `prompts/recipe.md`, `tests/test_recipes.py`

**Interfaces:**
- Consumes: `PlannedMeal`, `Profile`, `Recipe`, `compute_nutrition`, `check_recipe`.
- Produces: `generate_recipe(meal: PlannedMeal, profile: Profile, index: NutritionIndex, llm=None, session_id: str | None = None) -> tuple[Recipe, list[str]]`.

- [ ] **Step 1: Failing tests** (same fake-LLM pattern as Task 8, with fixture index from Task 3):
  - `test_recipe_nutrition_filled_by_code`: the fake returns a recipe with `nutrition=None` → the result has `nutrition` computed from the index.
  - `test_recipe_revises_once_on_violation`: the first recipe contains paneer while dairy is excluded, the second is clean → `[]`.
  - `test_recipe_gives_up_after_one_revision`.

- [ ] **Step 2: Write `prompts/recipe.md`.** Home-cook role, 1 serving, grams for every ingredient plus a household `display_qty`, ingredient names that are simple grocery terms ("toor dal", not "tempered lentils"), and a reminder of the hard rules.

- [ ] **Step 3: Implement.** Generate → `compute_nutrition` → `check_recipe` → revise once with violations. Use `run_config("generate_recipe", session_id)`.

- [ ] **Step 4: Run `pytest tests/test_recipes.py -v`.** Expected: 3 passed.

- [ ] **Step 5: Commit** `feat: recipe chain with grounded nutrition and rule check`.

---

### Task 10: Shopping agent, propose only (B)

**Files:**
- Create: `core/shopping_agent.py`, `prompts/shopper.md`, `tests/test_shopping_agent.py`

**Interfaces:**
- Consumes: `InstamartClient`, `Recipe`, `Constraints`, `ProposedCart`, `find_exclusions`, `get_llm`, `run_config`.
- Produces: `async propose_cart(recipe: Recipe, constraints: Constraints, client: InstamartClient, address_id: str, session_id: str, llm=None) -> ProposedCart`; `filter_proposal(raw: ProposedCart, seen: dict[str, Product], recipe: Recipe, constraints: Constraints) -> ProposedCart`.

- [ ] **Step 1: Failing tests for `filter_proposal`** (pure function):
  - `test_drops_unseen_product_ids` *(Review Focus 1)*: proposal with ID "fake_999" not in `seen` → dropped, and its `for_ingredient` is added to `unmatched_ingredients`.
  - `test_price_and_name_taken_from_seen_not_agent`: agent says ₹10 but seen says ₹45 → item price 45.
  - `test_missing_ingredient_listed_unmatched` *(Review Focus 3)*: a recipe ingredient "hing" with no proposed item → in `unmatched_ingredients`.
  - `test_excluded_product_gets_warning`: product name "Jaggery powder" with added_sugar excluded → removed and a warning added.
  - `test_quantity_at_least_one`.

- [ ] **Step 2: Write `prompts/shopper.md`.** Shopper role. For each ingredient: search with a simple grocery query, pick the smallest pack that covers the grams needed, prefer plain/unsweetened variants that fit the rules, skip pantry staples only if the user said so (not in v1). Then call `get_cart` once, and **return the proposal; you cannot place orders or change the cart.**

- [ ] **Step 3: Implement `propose_cart`.**
  - Tools are two LangChain `@tool`s defined *inside* `propose_cart` as closures over `client`, `address_id` and a `seen: dict[str, Product]`: `search_products(query: str) -> list[dict]` (records results in `seen`) and `get_cart() -> list[dict]`. No other tools.
  - Agent: `create_agent(llm, tools, system_prompt=load_prompt_text("shopper.md"), response_format=ProposedCart, checkpointer=InMemorySaver())`.
  - Invoke with the recipe ingredients + hard rules as the user message, `config={**run_config("propose_cart", session_id), "configurable": {"thread_id": session_id}}`.
  - Read `result["structured_response"]` → `filter_proposal`.

- [ ] **Step 4: `@pytest.mark.llm test_propose_cart_against_standin`** (uses the Task 5 server fixture): a dal recipe → ≥3 items, all IDs in the catalogue, no jaggery.

- [ ] **Step 5: Run `pytest tests/test_shopping_agent.py -v`.** Expected: 5 passed (+1 with `-m llm`).

- [ ] **Step 6: Commit** `feat: ReAct shopping agent that proposes a cart from verified search results`.

---

### Task 11: Streamlit Home, Profile and Plan pages (A)

**Files:**
- Create: `app/Home.py`, `app/pages/1_Profile.py`, `app/pages/2_Plan.py`, `app/state.py`

**Interfaces:**
- Consumes: store, `extract_constraints`, `report_to_text`, `kcal_target`, `generate_plan`, `NutritionIndex.load`, `load_catalogue`.
- Produces: `app/state.py` with `current_profile() -> Profile | None`, `session_id() -> str` (uuid4 kept in `st.session_state`), `get_index()` (cached with `st.cache_resource`), and `st.session_state["selected_meal"]: PlannedMeal` for page 3.

- [ ] **Step 1: `Home.py`.** Title, the profile selector (`list_profiles()`, default "demo"), the medical disclaimer from Global Constraints, the current `INSTAMART_MODE` badge ("Stand-in store" / "Real Instamart"), and links to pages.

- [ ] **Step 2: `1_Profile.py`.** A form with every `Profile` field (meal slots as an editable `st.data_editor`), and a file uploader (pdf, png, jpg) → `report_to_text` → `extract_constraints` with a spinner. The constraints review is an `st.data_editor` over the hard rules, with **unverified rules highlighted** and requiring a tick in a "Confirm" column before saving. Soft prefs and notes are editable lists. It shows the computed `kcal_target` with an override input. Save → `save_profile`.

- [ ] **Step 3: `2_Plan.py`.** "Generate plan" (days slider 1–7, default 7) → `generate_plan` → `save_plan`. Show remaining violations as `st.warning`. The plan is shown as day tabs → meal cards (name, time, "est." kcal/macros, ₹ cost, with a "~" when `cost_is_estimate`). Each card has **"Cook it myself"** (sets `selected_meal`, `st.switch_page("pages/3_Cook_and_Cart.py")`) and a disabled **"Order from a restaurant (coming later)"**. The disclaimer is at the top.

- [ ] **Step 4: Manual check.** Run `streamlit run app/Home.py`. Load demo → upload `demo_prescription.pdf` → confirm rules → save → generate a 2-day plan → click Cook. Expected: it lands on page 3 with the meal in state, and the trace is visible in LangFuse.

- [ ] **Step 5: Commit** `feat: Streamlit profile and plan pages`.

---

### Task 12: Cook & Cart page (B)

**Files:**
- Create: `app/pages/3_Cook_and_Cart.py`

**Interfaces:**
- Consumes: `selected_meal`, `generate_recipe`, `InstamartClient.from_env`, `propose_cart`, `push_cart`, `cart_total`, `below_minimum`, `run_sync`.

- [ ] **Step 1: Recipe section.** Generate on load (cached in session per meal name). Show ingredients, steps, and the grounded nutrition table, with `estimated_items` marked "estimate". Show violations as `st.error`. The disclaimer is at the top.

- [ ] **Step 2: Address + proposal.** An address selectbox from `get_addresses`. **"Find ingredients on Instamart"** → `propose_cart` with a spinner. Show the proposal as an `st.data_editor` (include checkbox, product, pack, ₹, qty, for ingredient, reason) plus "Not found" and warnings lists. Below it, show **the existing cart lines** (from `get_cart`), labelled "Already in your cart (kept)", and the merged total.

- [ ] **Step 3: Confirm.** "Add to my Instamart cart" is enabled only when ≥1 item is ticked, and requires a second confirmation (`st.dialog`). On confirm → `push_cart` → show the resulting cart and total. If `below_minimum`, show `st.warning("Instamart needs ₹99 minimum…")`. Finish with "Open the Instamart app to review and pay. This app never places orders." In stand-in mode, the resulting cart table *is* the demo's "ingredients appear in the cart" moment.

- [ ] **Step 4: Manual check against the stand-in.** Before confirming, `data/standin_cart.json` is unchanged. After confirming, it has the old lines + the ticked ones.

- [ ] **Step 5: Commit** `feat: cook and cart page with confirm-before-update`.

---

### Task 13: Progress logic + page (B)

**Files:**
- Create: `core/progress.py`, `app/pages/4_Progress.py`, `tests/test_progress.py`

**Interfaces:**
- Consumes: `ProgressLog`, `WeightEntry`, `Checkin`, `load_log`, `save_log`.
- Produces: `upsert_weight(log, entry) -> ProgressLog`, `upsert_checkin(log, checkin) -> ProgressLog`, `current_streak(checkins: list[Checkin], today: date) -> int`.

- [ ] **Step 1: Failing tests `tests/test_progress.py`**:
  - `test_streak_counts_consecutive_yes`: yes on the 18th, 19th and 20th, today 20th → 3.
  - `test_partly_pauses_not_resets`: yes 17, partly 18, yes 19, yes 20 → 3.
  - `test_no_resets`: yes 17, no 18, yes 19, yes 20 → 2.
  - `test_missing_day_breaks`: yes 17, (none 18), yes 19, yes 20 → 2.
  - `test_today_not_yet_logged_counts_from_yesterday`: yes 18, yes 19, today 20 with no entry → 2.
  - `test_upsert_checkin_replaces_same_day`.
  - `test_upsert_weight_sorted_by_day`.

- [ ] **Step 2: Implement `core/progress.py`.** Walk back day by day from today (or yesterday if today is unlogged): yes → +1, partly → continue without adding, no or missing → stop.

- [ ] **Step 3: Run `pytest tests/test_progress.py -v`.** Expected: 7 passed.

- [ ] **Step 4: `4_Progress.py`.**
  - Weight form (date, kg, optional waist, which is cut-order item 5).
  - Line chart of weight with a horizontal target line (`target_weight_kg`).
  - Today's check-in radio (yes/partly/no) with a save button.
  - A big streak number (`st.metric`) and a 14-day check-in strip.

  Show the page if `goal_type == "fitness"` or `target_weight_kg` is set. Otherwise show only the check-in and streak.

- [ ] **Step 5: Seed the demo.** `scripts/seed_demo_log.py` writes 4 weeks of plausible weigh-ins (72 → 70.4 kg) and check-ins with one "partly" and one "no" into the demo log, so the dashboard has something to show.

- [ ] **Step 6: Commit** `feat: progress log, streak and dashboard page`.

---

### Task 14: Real Instamart mode (B, cut first)

**Files:**
- Create: `core/instamart_auth.py`
- Modify: `core/instamart.py` (`from_env` real branch)

**Interfaces:**
- Produces: `get_oauth(server_url: str) -> httpx.Auth`, using `mcp.client.auth.OAuthClientProvider` with dynamic client registration, `redirect_uri="http://localhost:8766/callback"`, and tokens stored in `data/.instamart_tokens.json` (gitignored).

- [ ] **Step 1: Precondition.** The Builders Club application must be approved and the redirect URI allowlisted. If not, skip this task. The report's "Real integration" section then describes the access process and shows the stand-in.

- [ ] **Step 2: Implement `get_oauth`** following Swiggy's developer quickstart. The `redirect_handler` opens the browser with `webbrowser.open`. The `callback_handler` runs a one-shot local HTTP server on 8766 that captures `code`/`state`. Token storage implements the SDK's `TokenStorage` protocol over the JSON file.

- [ ] **Step 3: Wire `InstamartClient.from_env()` real branch** to `INSTAMART_URL` + `get_oauth`. Fill in `_to_product` / `_to_cart_line` / `_to_address` for the real response fields (from the Task 4 Step 1 table).

- [ ] **Step 4: Manual verification on the team's own account.**
  1. `INSTAMART_MODE=real`, then complete the login.
  2. Run `get_addresses`; the Bangalore address should appear.
  3. Search "toor dal".
  4. Run the Cook & Cart flow with 1–2 cheap items.
  5. Open the Instamart app: the items are in the cart, and earlier cart items are still there.

  **Do not check out.**

- [ ] **Step 5: Commit** `feat: real Instamart mode via OAuth`.

---

### Task 15: End-to-end script, prompt comparison, report material (both)

**Files:**
- Create: `scripts/demo_run.py`, `notebooks/prompt_comparison.ipynb`, `docs/report_outline.md`

- [ ] **Step 1: `scripts/demo_run.py`.** This is the spec's scripted end-to-end run against the stand-in. Load demo → extract from the PDF → 1-day plan → first lunch → recipe → `propose_cart` → `push_cart` → print cart. All runs share one `session_id`, so LangFuse groups them into one session. Run it with a key. Expected: the cart prints with the items, and one LangFuse session shows extract → plan → recipe → agent with token/cost totals.

- [ ] **Step 2: Notebook (cut-order item 3).** A naive prompt ("make a diabetic meal plan") vs `prompts/planner.md` on the demo profile. Compare JSON validity, rule violations from `check_plan`, and tokens. If cut, put the same comparison as a small table in the report.

- [ ] **Step 3: `docs/report_outline.md`.** Sections:
  - Problem
  - Architecture diagram
  - Syllabus mapping (spec §5.4 table, with file references per row)
  - Prompt design (each prompt file + which of the five principles it uses)
  - Safety design (anti-goals and how code enforces them)
  - LangFuse evidence (screenshots list: session view, one agent trace, cost/latency)
  - Instamart integration and access process
  - Limitations and future work (restaurant ordering, reminders)

- [ ] **Step 4: Full test run.** Run `pytest -v` and expect all non-llm tests to pass. Then run `pytest -m llm -v` once with a key and expect it to pass.

- [ ] **Step 5: Rehearse the demo twice.** Use a fresh stand-in cart with one pre-existing item, to show that it's kept.

- [ ] **Step 6: Commit** `docs: demo script, prompt comparison, report outline`.
