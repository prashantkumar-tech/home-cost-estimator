# Home Cost Estimator — Build Plan

## What we're building

A multi-agent system that takes a user's free-text description of a home maintenance
project (painting or cleaning) and returns a realistic cost estimate with a line-item
breakdown (low / mid / high range).

The goal is NOT just to build an estimator — it's to deliberately exercise every major
multi-agent architecture pattern so the builder deeply understands each one.

---

## Project types supported (MVP)

- **Painting** — interior or exterior, sq footage drives cost
- **Cleaning** — regular, deep clean, or move-in/move-out, sq footage + room count drives cost

---

## Directory layout

```
home-cost-estimator/
├── agents/
│   ├── __init__.py
│   ├── intent_agent.py       # Step 2
│   ├── scope_agent.py        # Step 3
│   ├── labor_agent.py        # Step 4
│   ├── material_agent.py     # Step 4
│   ├── synthesis_agent.py    # Step 5
│   └── critique_agent.py     # Step 5
├── models/
│   ├── __init__.py
│   └── schemas.py            # Step 1 — shared Pydantic data contracts
├── data/
│   └── cost_tables.json      # Step 1 — hardcoded unit costs (BLS data in v2)
├── prompts/
│   ├── intent.txt
│   ├── scope_painting.txt
│   ├── scope_cleaning.txt
│   ├── labor.txt
│   ├── material.txt
│   ├── synthesis.txt
│   └── critique.txt
├── orchestrator.py           # Step 6 — wires all agents together
├── main.py                   # Step 6 — CLI entry point
├── requirements.txt
└── .env.example
```

---

## Build steps (iterative)

### Step 1 — Shared data models (`models/schemas.py` + `data/cost_tables.json`)
**Pattern taught:** Typed agent contracts (why agents must speak in schemas, not strings)

Key models:
- `ProjectType` enum: PAINTING, CLEANING
- `ProjectSpec` — structured scope (sq footage, rooms, surface type, location, etc.)
- `LaborEstimate` — hours × rate with confidence
- `MaterialEstimate` — line items with unit costs
- `CostEstimate` — final output: low/mid/high + breakdown

---

### Step 2 — IntentAgent (`agents/intent_agent.py`)
**Pattern taught:** The simplest possible agent — one focused LLM call with structured output

- Input: raw user string ("I want to paint my living room")
- Output: `ProjectType` (PAINTING or CLEANING)
- Uses: OpenAI with `response_format=json_object`
- Key lesson: an agent is not magic — it's a function with an LLM inside

---

### Step 3 — ScopeAgent (`agents/scope_agent.py`)
**Pattern taught:** ReAct (Reason → Act → Observe loop)

- Input: `ProjectType` + user's original message
- Behavior: asks 3-5 targeted clarifying questions (different per project type),
  waits for answers, then produces a `ProjectSpec`
- Key lesson: agents can be stateful and iterative, not just one-shot

Painting questions:
1. Interior or exterior?
2. Approximate square footage of surfaces to be painted?
3. How many coats? (or: current condition — good/fair/poor)
4. What city/zip are you in?
5. Premium, standard, or budget paint?

Cleaning questions:
1. How many rooms / square footage of the home?
2. Type: regular maintenance, deep clean, or move-in/move-out?
3. Any special areas (carpet, oven, windows)?
4. City/zip?

---

### Step 4 — LaborAgent + MaterialAgent (`agents/labor_agent.py`, `agents/material_agent.py`)
**Pattern taught:** Parallel fan-out — two agents running simultaneously

- Both receive the same `ProjectSpec`
- LaborAgent: looks up hourly rate for the trade (painter/cleaner) × metro area
  from `cost_tables.json`, calculates hours, returns `LaborEstimate`
- MaterialAgent: looks up unit costs (paint per sq ft, supplies), returns `MaterialEstimate`
- Key lesson: agents that don't depend on each other should always run in parallel
  (ThreadPoolExecutor or asyncio)

---

### Step 5 — SynthesisAgent + CritiqueAgent
**Pattern taught:** Debate / Critique pattern

- SynthesisAgent: receives `LaborEstimate` + `MaterialEstimate`, produces a
  `CostEstimate` (low/mid/high with line items)
- CritiqueAgent: independently evaluates the estimate against known benchmarks
  in `cost_tables.json`, returns a `CritiqueResult` (validated / flagged with reason)
- Key lesson: a second agent checking the first catches hallucinations and outliers

---

### Step 6 — Orchestrator + CLI (`orchestrator.py`, `main.py`)
**Pattern taught:** Supervisor / Plan-and-Execute

- Orchestrator drives the full pipeline:
  1. IntentAgent → ProjectType
  2. ScopeAgent → ProjectSpec (multi-turn)
  3. [Parallel] LaborAgent + MaterialAgent → estimates
  4. SynthesisAgent → CostEstimate
  5. CritiqueAgent → final validated output
- main.py: simple CLI loop that hands user input to the orchestrator

---

## Technology choices

| Decision | Choice | Why |
|---|---|---|
| LLM | OpenAI (gpt-4.1-mini) | Already have the key; cheap for iteration |
| Orchestration | Roll our own | Understand fundamentals before using a framework |
| Agent communication | Pydantic models | Typed, validated, self-documenting |
| Data | Local JSON (cost_tables.json) | No API dependency; fast; testable |
| Concurrency | `concurrent.futures.ThreadPoolExecutor` | Simple parallel fan-out |

---

## Agentic patterns exercised

| Pattern | Where |
|---|---|
| Focused single-call agent | IntentAgent |
| ReAct loop | ScopeAgent |
| Parallel fan-out | LaborAgent + MaterialAgent |
| Synthesis / aggregation | SynthesisAgent |
| Debate / critique | CritiqueAgent |
| Supervisor / orchestrator | orchestrator.py |

---

## How to run (once built)

```bash
cd ~/projects/home-cost-estimator
cp .env.example .env        # add your OPENAI_API_KEY
pip install -r requirements.txt
python main.py
```
