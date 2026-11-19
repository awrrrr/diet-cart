# Diet-Aware Shopping Assistant — Design

*Coursework project for CSAEC510 Prompt Engineering (1 credit). Team of two. Written 2026-11-20.*

## 1. Intent

This is an AI assistant for people who have to stick to a strict diet. They may have a medical condition (Crohn's, diabetes and similar) where a doctor or dietitian has prescribed dietary changes. Or they may have a fitness goal such as losing weight or gaining muscle.

The assistant:
1. builds a profile of the person: their goals, prescriptions or reports, body stats, meal timings and habits;
2. creates a meal plan within their budget;
3. for a meal they choose to cook, provides the recipe and puts the ingredients into their **Swiggy Instamart cart** through Swiggy's MCP server;
4. tracks their progress over time with weigh-ins, a dashboard and an adherence streak.

**Why it exists:** it is a coursework proof of concept that applies the whole syllabus (Units I–V) in one working, end-to-end application.

**What success looks like:** a live demo that runs end to end without help:

> Open the app → a pre-built example profile (with an uploaded prescription) is shown → generate a diet plan for that profile → pick one meal → choose "cook it myself" → see the recipe → the agent searches Instamart for each ingredient, shows the proposed cart for confirmation → ingredients appear in the Instamart cart.

The UI should be basic but genuinely usable. It does not need to be polished.

## 2. Goals, non-goals, anti-goals

**Goals**
- Profile onboarding covering: goal type (medical / fitness), free-text goals, body attributes (height, weight, sex, age), meal timeline, habits (alcohol, smoking, exercise frequency, eating out / social eating), food preferences (veg / non-veg / egg, cuisines, dislikes, allergies), daily or weekly food budget in ₹.
- Upload a prescription or diagnostic report (PDF or photo). The assistant extracts the dietary rules from it (for example "low residue", "carbs ≤ 45 g per meal", "avoid dairy") into structured constraints, and the user confirms or edits them.
- Diet plan generation: a multi-day plan (default 7 days) with meals placed at the user's meal times, estimated macros and calories per meal, and an estimated cost that stays within budget.
- A recipe for any meal in the plan.
- Cook flow: ingredients → Instamart product search → proposed cart → user confirms → cart updated.
- Progress page: log weight (and optional other measurements), chart over time, daily adherence check-in that drives a streak.
- Profile updates: upload a newer report or edit any field; the next plan uses the updated profile.
- LangFuse tracing of every LLM call and agent run, showing token usage, latency and cost.

**Non-goals (for this PoC)**
- **Restaurant ordering (Swiggy Food / Zomato).** It is part of the long-term idea but not the demo. The code should leave room for a second "order" agent, but it is not built. *(My call: the demo is built around the cook flow, and a second live integration doubles the risk.)*
- Automatic periodic reminders or notifications. The user opens the app and logs data.
- Multiple users, login or deployment. It runs locally for one user at a time, with profiles stored on disk.
- Mobile app.

**Anti-goals: failures even if the app "works"**
- **It never checks out or pays.** The agent fills the cart only. The user pays in the Instamart app.
- **It never wipes the user's existing cart.** `update_cart` replaces the whole cart, so the agent must read the current cart and merge into it.
- **It never adds to the cart without the user's explicit confirmation** of the proposed items and total.
- **It never diagnoses or overrides a professional.** Constraints from a prescription are hard rules. The assistant follows them and never relaxes them. Every plan page shows a short "not medical advice" note.
- **It never invents nutrition numbers.** Calories and macros come from the nutrition dataset through retrieval. If no match is found, the value is marked as an estimate.

## 3. Constraints

- **Time and effort:** one-credit course, two people. The scope above is the ceiling.
- **Deadline:** everything is due by the end of next week (about **Fri 2026-11-27**). Deliverables are the working demo, a **written report** and a **short viva**.
- **Language:** Python, matching the course labs.
- **LLM access:** a ChatGPT subscription (Go/Plus) **does not include API access**. The app needs an API key, which is billed separately. Use either an OpenAI API key with a few dollars of credit (a small model such as `gpt-4o-mini` / `gpt-5-mini` costs pennies for the whole project) or Gemini's free API tier. The provider is configurable through LangChain's `init_chat_model`. The default is OpenAI, since the syllabus teaches OpenAI function calling.
- **Swiggy Instamart MCP** (`https://mcp.swiggy.com/im`, Streamable HTTP, OAuth 2.1 + PKCE with dynamic client registration):
  - Production access is invite-based through Swiggy Builders Club. **Apply immediately** (builders@swiggy.in). Local development needs no approval.
  - Instamart has a ₹99 minimum order and only serves certain areas.
  - Tools used: `get_addresses`, `search_products`, `get_cart`, `update_cart`. Tools never called: `checkout`, `confirm_order`, and the payment tools.
- **Instamart stand-in:** because approval is not guaranteed, the project ships a **local stand-in MCP server** that exposes the same tool names and argument shapes over a seeded product catalogue (about 150 common Indian grocery items with prices). A single config setting (`INSTAMART_MODE=real|standin`) switches between the two. The agent code is identical in both modes.

## 4. Approaches considered

| Approach | Trade-off | Verdict |
|---|---|---|
| **1. All-Python: Streamlit UI + LangChain/LangGraph + MCP adapters + FAISS + LangFuse** | One codebase and quick for two people. Matches the course labs. The UI is functional rather than beautiful. | **Chosen** |
| 2. FastAPI backend + React frontend | Nicer UI and dashboard, but about twice the work across two codebases. | Not chosen: polish isn't the goal |
| 3. TypeScript / Next.js + LangChain.js | Moves away from the Python course material. | Dropped |

The user was happy with any approach, so the choice of approach 1 is mine.

## 5. Design

### 5.1 Components

```
app/                      Streamlit multipage UI
  1_Profile.py            onboarding form + report upload + constraint review
  2_Plan.py               generate / view weekly plan, pick a meal
  3_Cook_and_Cart.py      recipe → proposed cart → confirm → push to Instamart
  4_Progress.py           weigh-ins, chart, adherence check-in, streak
core/
  profile.py              Pydantic models (Profile, Constraints, Habits…) + JSON/SQLite store
  extraction.py           report → structured Constraints (LLM, structured output)
  nutrition_rag.py        FAISS index over nutrition dataset; lookup(ingredient) → per-100g macros
  planner.py              LCEL chain: profile + constraints + retrieved foods → MealPlan (Pydantic)
  recipes.py              LCEL chain: meal → Recipe (ingredients with quantities, steps)
  shopping_agent.py       LangGraph ReAct agent over Instamart MCP tools
  llm.py                  provider config; LangFuse callback attached here
standin_instamart/        FastMCP server with same tool names + seeded catalogue JSON
data/                     nutrition dataset, FAISS index, profiles, logs
```

### 5.2 Flow by page

**Profile.** This is a form with every field listed in the goals. The example demo profile is preloaded from `data/profiles/demo.json`, for example a 32-year-old with Type 2 diabetes, a sample prescription PDF, a vegetarian diet and ₹300/day. On upload, the report is turned into text (PDF text extraction, or image → vision model). It is split into chunks if it is long, then passed to the extraction chain. That chain returns `Constraints` (hard rules and soft preferences, each with a quote from the source). The user confirms or edits the constraints in a table before they are saved.

**Plan.** The planner chain receives the profile, the confirmed constraints and candidate foods retrieved from the nutrition RAG. It uses a dietitian role prompt and few-shot examples of good plan entries. It returns a `MealPlan` (days → meals → name, time, est. kcal/macros, est. cost) as validated structured output. A post-check in code verifies daily calorie targets and budget totals, and asks for a revision once if they fail. The user picks a meal and chooses "cook it myself". An "order from a restaurant" button is shown but disabled (marked as coming later).

**Cook & Cart.** The recipe chain produces the ingredients with quantities and the steps. The shopping agent (ReAct, with short-term memory for the session) then:
1. reads `get_addresses` and uses the default address (or the one picked in the UI);
2. calls `search_products` for each ingredient and picks the best match based on pack size vs. quantity needed, price, and the profile's constraints (e.g. no sugar-added variants for a diabetic);
3. calls `get_cart`;
4. **returns a proposed cart to the UI** (product, pack, price, why chosen, plus the merged existing items) and stops.

The user reviews the proposal, removes or swaps items, and clicks Confirm. Only then does the app call `update_cart` with the merged list. A note appears if the total is under ₹99. A link or instruction points to the Instamart app to finish the order.

**Progress.** The user logs weight and date (and optionally waist and other measurements). A line chart shows weight against the goal. The daily check-in asks "Did you follow today's plan?" (yes / partly / no). The streak counts consecutive "yes" days. A "partly" pauses the streak without resetting it *(my call: being harsh on social-eating days is demotivating, which works against the habit-forming goal)*. This page is shown for fitness goals and also for medical goals that involve weight.

### 5.2a Grounding, rule checks and costs *(my calls, after the review)*

- **Where the numbers come from.** The plan's per-meal calories and macros are shown as **estimates** and labelled that way. Once a meal has a recipe, its ingredients and gram amounts are looked up in the nutrition RAG and summed in code. That makes the recipe's numbers the exact, grounded figures. Ingredients with no match are marked as estimates.
- **Calorie target.** If the prescription states a calorie target, that is used. Otherwise it is calculated with the Mifflin-St Jeor formula × an activity factor from exercise frequency, then adjusted for the goal (deficit for weight loss, surplus for muscle gain). The user can override it on the Profile page.
- **Checking hard rules in code.** `Constraints.hard` is a list of machine-checkable rules:
  - `exclude`: lists of ingredients or categories, such as dairy, added sugar or high-fibre items for low-residue diets;
  - `nutrient_limit`: a nutrient, an operator, a value and a scope (per meal or per day).

  Extraction must produce rules in this form, plus free-text `notes` for anything that can't be checked. Code checks every recipe against the hard rules before it reaches the cart step. A violation triggers one revision, and if it still fails it is shown to the user. Plans are checked against the exclusion rules only, since plan macros are estimates.
- **Costs.** The plan's cost estimates use a static price table: the stand-in catalogue's prices, which are realistic Bangalore Instamart prices. These are used in both modes. The cart step shows live prices in real mode.

### 5.3 Data

- **Nutrition dataset:** an Indian food composition table (IFCT 2017 has CSV versions available as open-source). USDA FoodData Central is a fallback for items it is missing. The dataset is embedded once into a FAISS index of food names and descriptions, with nutrient values stored as metadata.
- **Profile, logs, plans:** local JSON files or SQLite. Builder's call.

### 5.4 Syllabus coverage (for the report and viva)

| Unit | Where it shows up |
|---|---|
| I: Five principles, LLM basics | Every prompt is written to give direction, specify format, provide examples, evaluate quality (the plan post-check) and divide labour (separate extraction → planning → recipe → shopping steps). A short notebook compares a naive prompt with a principled one for the planner. |
| II: Structured generation, role prompting, chunking, hallucination reduction | JSON/Pydantic outputs everywhere. Dietitian and shopper roles. Long reports split into chunks. Extracted constraints must quote the source, and nutrition values come from retrieved data. |
| III: LangChain, LCEL, function calling, few-shot | Planner and recipe built as LCEL chains with prompt templates. Few-shot plan examples. Function or tool calling in the agent. Prompts saved as files and loaded at runtime. |
| IV: RAG with FAISS, ReAct agents, memory | Nutrition RAG over FAISS. ReAct shopping agent with MCP tools. Profile acts as long-term memory and the session cart conversation as short-term memory. |
| V: LangFuse | Callback on every chain and agent. The demo shows one cook-flow run traced end to end on the LangFuse dashboard, with tokens, latency and cost. |

## 6. Decisions made

- Python + Streamlit + LangChain/LangGraph + `langchain-mcp-adapters` + FAISS + LangFuse.
- The demo centres on the cook → Instamart cart flow with a preloaded example profile.
- The agent stops at the cart: it never checks out, always confirms first and merges with the existing cart.
- Real Instamart and the stand-in are switchable through config.
- The LLM provider is configurable, with OpenAI API as the default.
- **The demo targets the real Instamart cart** on the team's own Swiggy account at a serviceable Bangalore address. The stand-in is built **first** while the Builders Club application is pending, so all other work is not blocked. Real-mode OAuth comes after it and is the main demo path once approved. If approval hasn't arrived by demo day, the demo runs on the stand-in.

## 7. Left to the builder

- Choosing between JSON files and SQLite, the exact Pydantic field names, and the Streamlit layout details.
- The exact model names and embedding model.
- Picking and cleaning the nutrition CSV, and the size and contents of the stand-in catalogue.
- Writing the demo profile and a realistic sample prescription. These must be fictional, not real patient data.
- How the OAuth login for real Instamart is triggered from the app, following Swiggy's developer quickstart.
- Testing level: unit tests for the post-checks, cart merge logic and streak logic, plus one scripted end-to-end run against the stand-in. Nothing heavier.

## 8. Schedule, split and cut order *(my calls)*

There are seven days and two people, so the work splits into two tracks that only meet at the agent's interface: "here is a recipe → propose a cart".

- **Person A (the brain):** LLM config + LangFuse, profile models, demo profile + sample prescription, nutrition RAG, extraction / planner / recipe chains with their code checks, Streamlit Profile and Plan pages.
- **Person B (the hands):** stand-in Instamart MCP server + catalogue/price table, shopping agent, cart merge + confirm, Cook & Cart page, real Instamart OAuth, Progress page.

| Day | A | B |
|---|---|---|
| Sat 21 – Sun 22 | Repo skeleton, `llm.py` + LangFuse, Pydantic models, demo profile, nutrition CSV → FAISS | Stand-in MCP server + catalogue; **send Builders Club application** if not already done |
| Mon 23 | Extraction chain + constraint review UI | Shopping agent against the stand-in (search → propose) |
| Tue 24 | Planner + recipe chains, calorie/budget/rule checks | Cart merge + confirm + `update_cart`; Cook & Cart page |
| Wed 25 | Join everything: full demo flow on the stand-in, end to end | Progress page (weigh-ins, chart, streak) |
| Thu 26 | Report: syllabus mapping, prompt design, LangFuse screenshots | Real Instamart mode if approved; otherwise polish the stand-in demo |
| Fri 27 | Rehearse demo + viva prep (both) | ← |

**Cut order if time runs short** (cut the first item first):
1. Real Instamart mode (the demo falls back to the stand-in, and the report explains the access process)
2. Photo uploads for reports (PDF only)
3. The naive-vs-principled prompt notebook (it becomes a short before/after table in the report)
4. USDA fallback for nutrition data
5. Extra measurements on the Progress page (keep weight + streak only)

These are never cut: the profile, prescription extraction, the plan, the recipe, the agent filling the cart with confirmation, and LangFuse tracing.

**Report and viva:** the report is built from §5.4 (syllabus coverage), the prompt files themselves, and LangFuse traces/screenshots of one end-to-end run. Each person should be able to explain the other's track at the viva.
