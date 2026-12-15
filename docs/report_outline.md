# Report outline — Diet Cart (CSAEC510 Prompt Engineering)

## 1. Problem
People on strict diets (Type 2 diabetes, Crohn's, fitness goals) must turn a prescription into daily meals and groceries. Diet Cart reads the prescription, plans budgeted meals, writes grounded recipes, and fills a Swiggy Instamart cart through MCP, but only after the user confirms.

## 2. Architecture (diagram)
Streamlit pages → `core/` chains and agent → Instamart MCP (stand-in or real). Draw it as:

Profile + report PDF → **extraction chain** → Constraints (hard rules with quotes) → **planner chain** (+ nutrition RAG candidates, + price table) → MealPlan → code checks → **recipe chain** → Recipe → nutrition computed from **FAISS/IFCT** → code checks → **ReAct shopping agent** (search + read-cart tools only) → ProposedCart → code filter → user confirms → `push_cart` (merge + `update_cart`) → Instamart cart. LangFuse traces every step.

## 3. Syllabus mapping (with files)
| Unit | Topic | Where |
|---|---|---|
| I | Five principles of prompting | `prompts/*.md`: direction (role + priorities), format (Pydantic schemas), examples (`plan_examples.json`, extraction examples), evaluate quality (`core/checks.py` + one revision pass), divide labour (extract → plan → recipe → shop) |
| I | LLMs, embeddings | `core/llm.py` (provider-agnostic `init_chat_model`), `core/nutrition.py` (embeddings + FAISS) |
| II | Structured output (JSON) | `with_structured_output(MealPlan / Recipe / Constraints)`, `response_format=ProposedCart` |
| II | Role prompting | dietitian's transcriber (`extraction.md`), clinical dietitian (`planner.md`), home cook (`recipe.md`), shopper (`shopper.md`) |
| II | Chunking text | `core/extraction.chunk_text` (RecursiveCharacterTextSplitter) + `merge_constraints` |
| II | Avoiding hallucinations with reference | verbatim `source_quote` + `verify_quotes`; nutrition from IFCT, not the model; agent product IDs and prices must come from real search results (`filter_proposal`) |
| III | LangChain, prompt templates, LCEL | `prompt \| llm.with_structured_output(...)` chains in `planner.py`, `recipes.py`, `extraction.py` |
| III | Function / tool calling | agent tools `search_products`, `get_cart` (`core/shopping_agent.py`); MCP tool calls (`core/instamart.py`) |
| III | Few-shot templates | `FewShotChatMessagePromptTemplate` in `core/planner.py` |
| III | Saving / loading prompts | `prompts/` folder + `core/prompts.load_prompt_text` |
| IV | RAG with FAISS | `core/nutrition.py` (IFCT 2017, 554 foods), used for candidate foods and recipe nutrition |
| IV | ReAct agents, tools | `langchain.agents.create_agent` shopping agent |
| IV | Memory | long-term: saved profile + progress log; short-term: `InMemorySaver` thread per session |
| V | LangFuse observability | `core/llm.run_config` attaches the LangFuse callback with a session id to every chain and agent run |

## 4. Prompt design
For each prompt file: its goal, which of the five principles it uses, and one before/after improvement.

Results from `notebooks/prompt_comparison.ipynb` (15 Dec 2026, `gemini-3.5-flash-lite`, 1-day plans, average of 3 runs each):

| | Naive prompt | Principled prompt |
|---|---|---|
| Uses the patient's meal times | 0 of 3 runs | 3 of 3 runs |
| Cost per day | Rs 188 | Rs 144 |
| Calories (target 1400) | 1355 | 1343 |
| Issues found by `check_plan` | 0 | 0 |
| Meals over 45 g carbs (recomputed from IFCT) | 1.0 | 2.3 |
| Highest-carb meal | 54 g | 60 g |
| Tokens | 1,174 | 4,136 |
| Time | 4 s | 10 s |

Discussion: the principled prompt followed the patient's schedule and cost less, but it did worse on the carb limit even though it was told the limit. It claimed 44-45 g while the ingredients added up to more. Prompting shapes the answer; arithmetic needs code and real data. `check_plan` did not catch this because it does not check carb limits on plans; the recipe step does. Limits: three runs, one model, one patient.

## 5. Safety design (anti-goals and how code enforces them)
- Never checks out: `core/instamart.ALLOWED_TOOLS` excludes checkout/payment tools; the stand-in doesn't implement them.
- Never wipes the cart: `core/cart.merge_cart` + `push_cart` always read and merge first (tested).
- Never adds without confirmation: the agent has no write tool; only the Confirm dialog calls `push_cart` (UI test).
- Never relaxes a prescription: banned foods are checked in code on plans, recipes and products; per-meal limits such as carbs are checked on recipes, using IFCT values (plans are not checked for them); unverified rules are highlighted and still enforced.
- Never invents nutrition: IFCT values, with estimates labelled.

## 6. LangFuse evidence (screenshots)
1. Sessions view: one demo session grouping extract → plan → recipe → agent.
2. The agent trace: tool calls (`search_products` ×N, `get_cart`), final structured output.
3. Token usage, latency and cost per step; total for one end-to-end run.

## 7. Instamart integration
MCP over Streamable HTTP; tools used; why `update_cart` needs merge; OAuth 2.1 + PKCE with dynamic client registration; Builders Club access process; the stand-in server mirrors the real schemas so the same client works in both modes.

## 8. Limitations and future work
Restaurant ordering (Swiggy Food / Zomato MCP), reminders, multi-user accounts, better pack-size optimisation, clinician review of rule extraction, a larger regional food database.
