# Home Cost Estimator — Architecture & Data Flow

## Overview

A multi-agent pipeline that accepts a free-text home project description and returns a
validated cost estimate (low / mid / high range) with a line-item breakdown.

Each agent has a single, typed responsibility. Agents communicate exclusively through
Pydantic models — never raw strings or dicts — so every hand-off is validated at runtime.

> **Viewing this diagram**
> The data flow diagram below uses [Mermaid](https://mermaid.js.org/) syntax.
> Open it in any of these free tools:
> - **VS Code** — install the [Markdown Preview Mermaid Support](https://marketplace.visualstudio.com/items?itemName=bierner.markdown-mermaid) extension, then open Preview
> - **Obsidian** — renders Mermaid natively, no plugin needed
> - **Mermaid Live Editor** — paste the diagram block at [mermaid.live](https://mermaid.live)
> - **GitHub / GitLab** — renders automatically in any `.md` file

---

## Data Flow Diagram

```mermaid
flowchart TD
    User(["👤 User\n(free-text input)"])
    CLI["main.py\nCLI entry point"]
    ORCH["orchestrator.py\nSupervisor"]

    subgraph Step1["Step 1 — Intent Classification"]
        INTENT["IntentAgent\nagents/intent_agent.py\n─────────────────\nPattern: Single focused LLM call\nModel: gpt-4.1-mini (JSON mode)"]
    end

    subgraph Step2["Step 2 — Scope Gathering"]
        SCOPE["ScopeAgent\nagents/scope_agent.py\n─────────────────\nPattern: ReAct loop\nModel: gpt-4.1-mini (multi-turn)"]
    end

    subgraph Step3["Step 3 — Parallel Estimation  (ThreadPoolExecutor)"]
        LABOR["LaborAgent\nagents/labor_agent.py\n─────────────────\nPattern: Deterministic lookup\nSource: cost_tables.json"]
        MATERIAL["MaterialAgent\nagents/material_agent.py\n─────────────────\nPattern: Deterministic lookup\nSource: cost_tables.json"]
    end

    subgraph Step4["Step 4 — Synthesis"]
        SYNTH["SynthesisAgent\nagents/synthesis_agent.py\n─────────────────\nPattern: Aggregation\nModel: gpt-4.1-mini (JSON mode)"]
    end

    subgraph Step5["Step 5 — Critique"]
        CRITIQUE["CritiqueAgent\nagents/critique_agent.py\n─────────────────\nPattern: Debate / validation\nModel: gpt-4.1-mini (JSON mode)"]
    end

    DATA[("cost_tables.json\ndata/\n─────────────\nlabor rates by metro\npaint cost / sqft\ncleaning benchmarks")]
    OUT(["📋 Final Output\nlow / mid / high\n+ flags + summary"])

    User -->|"raw string"| CLI
    CLI -->|"raw string"| ORCH
    ORCH -->|"raw string"| INTENT
    INTENT -->|"ProjectType\n(PAINTING | CLEANING)"| ORCH
    ORCH -->|"ProjectType + history"| SCOPE
    SCOPE -->|"question or ProjectSpec"| ORCH
    ORCH <-->|"Clarifying Q&A\n(3–5 turns)"| User
    ORCH -->|"ProjectSpec"| LABOR
    ORCH -->|"ProjectSpec"| MATERIAL
    DATA -->|"hourly rates\nhours/sqft"| LABOR
    DATA -->|"unit costs\nbenchmarks"| MATERIAL
    LABOR -->|"LaborEstimate"| SYNTH
    MATERIAL -->|"MaterialEstimate"| SYNTH
    SYNTH -->|"CostEstimate"| CRITIQUE
    DATA -->|"benchmarks"| CRITIQUE
    CRITIQUE -->|"CritiqueResult"| OUT
```

---

## Agent Inventory

| Agent | File | Pattern | Input → Output |
|---|---|---|---|
| **IntentAgent** | `agents/intent_agent.py` | Single focused LLM call | `str` → `ProjectType` |
| **ScopeAgent** | `agents/scope_agent.py` | ReAct loop (multi-turn) | `ProjectType + str` → `ProjectSpec` |
| **LaborAgent** | `agents/labor_agent.py` | Deterministic table lookup | `ProjectSpec` → `LaborEstimate` |
| **MaterialAgent** | `agents/material_agent.py` | Deterministic table lookup | `ProjectSpec` → `MaterialEstimate` |
| **SynthesisAgent** | `agents/synthesis_agent.py` | Aggregation / LLM call | `LaborEstimate + MaterialEstimate` → `CostEstimate` |
| **CritiqueAgent** | `agents/critique_agent.py` | Debate / validation | `ProjectSpec + CostEstimate` → `CritiqueResult` |

---

## Data Contracts (`models/schemas.py`)

```
ProjectType ──────────► ProjectSpec ──────────► LaborEstimate ──┐
  PAINTING                 city                   hours             │
  CLEANING                 zip_code               hourly_rate       ├──► CostEstimate ──► CritiqueResult
                           PaintingSpec           subtotal          │      low              validated
                           CleaningSpec           confidence        │      mid              flags
                                                                    │      high             adjusted_*
                                             MaterialEstimate ──────┘      summary
                                               line_items[]
                                               subtotal
```

All models are Pydantic `BaseModel` subclasses. Every agent call is type-checked at
runtime — if an upstream agent returns bad data, the pipeline fails fast with a
`ValidationError` rather than silently passing garbage downstream.

---

## Concurrency Model

```
ScopeAgent returns ProjectSpec
          │
          ▼
    ┌─────────────────────────────────┐
    │   ThreadPoolExecutor(workers=2)  │
    │                                 │
    │  LaborAgent ──── LaborEstimate  │
    │  MaterialAgent ─ MaterialEstimate│
    │                                 │
    └──────────┬──────────────────────┘
               │  (both futures resolved)
               ▼
         SynthesisAgent
```

LaborAgent and MaterialAgent share no state and read only from `cost_tables.json`,
so they are safe to run concurrently without any locking.

---

## File Layout

```
home-cost-estimator/
├── agents/
│   ├── intent_agent.py       # Step 1 — ProjectType
│   ├── scope_agent.py        # Step 2 — ProjectSpec (ReAct)
│   ├── labor_agent.py        # Step 3a — LaborEstimate (parallel)
│   ├── material_agent.py     # Step 3b — MaterialEstimate (parallel)
│   ├── synthesis_agent.py    # Step 4 — CostEstimate
│   └── critique_agent.py     # Step 5 — CritiqueResult
├── models/
│   └── schemas.py            # Shared Pydantic contracts
├── data/
│   └── cost_tables.json      # Hardcoded unit costs and benchmarks
├── prompts/
│   ├── intent.txt
│   ├── scope_painting.txt
│   ├── scope_cleaning.txt
│   ├── synthesis.txt
│   └── critique.txt
├── orchestrator.py           # Supervisor — wires all agents
└── main.py                   # CLI entry point
```
