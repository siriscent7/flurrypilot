# 🤖 FlurryPilot — An Autonomous Agent over a From-Scratch SQL Engine

FlurryPilot is an autonomous **ReAct agent** that answers natural-language questions by driving **Flurry** — a SQL query engine I built from scratch in Java. It inspects the schema, generates SQL, executes it on Flurry, and **self-corrects** when the engine rejects a query. Runs entirely locally via [Ollama](https://ollama.com) — no API keys, no cloud.

This is a genuine agent — the LLM drives control flow through a *reason → act → observe* loop — not a one-shot text-to-SQL translator.

> **Headline:** Ask *"which cities have more than one user?"* — the agent generates a `HAVING` clause, my engine rejects it, the agent reads the error and rewrites the query to compute the same result a supported way. Watch it fail and recover, autonomously.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    Q[Natural-language question] --> A[ReAct Agent Core<br/>Ollama qwen2.5:7b]

    A -->|chooses a tool| T{Tool Registry}
    T --> S[inspect_schema<br/>ground on real columns]
    T --> V[validate_sql<br/>cheap syntax pre-check]
    T --> R[run_sql]

    R --> G[Read-only Guardrail<br/>blocks DROP/DELETE/UPDATE]
    G -->|SELECT only| BR[FlurryBridge<br/>Python ↔ Java subprocess]
    BR --> F[(Flurry SQL Engine<br/>Java — my from-scratch engine)]
    F -->|results OR clean error| A

    A <-->|recall past Q→SQL| M[(Memory<br/>SQLite)]
    A -->|reason → act → observe| A
    A --> ANS[Final Answer + reasoning trace]

    style R fill:#ffd27f,stroke:#333
    style F fill:#d4edda,stroke:#333
    style G fill:#ffe0e0,stroke:#333
```

---

## 🔑 Core Features

### Autonomous ReAct loop
Each step the LLM emits a JSON action (a tool call); the harness executes it, feeds the observation back, and the LLM decides the next step — until it emits a final answer. The model drives control flow, not a fixed script.

### Self-correction ★
Flurry returns errors as Java stack traces; the bridge strips them to clean, LLM-readable messages (`No such column in row: X`). The agent reads the error and rewrites — e.g. Flurry doesn't support `HAVING`, so the agent falls back to `GROUP BY … COUNT(*)` and filters the results itself. **The engine's error surface was designed to be agent-consumable.**

### Reliability enforced in code, not just prompt
Small models don't reliably follow instructions, so critical constraints live in the harness:
- **Repeat-breaker** — intercepts a query the agent already tried and forces a different action, structurally preventing infinite loops.
- **Read-only guardrail** — blocks destructive SQL (`DROP`/`DELETE`/`UPDATE`/`INSERT`) before it reaches the engine.

*Prompt for behavior; enforce safety in code.*

### Memory
Successful `question → SQL` pairs are stored; similar past questions (above a relevance threshold) are recalled as few-shot hints so the agent reuses known-good patterns. *(Keyword-based recall today; embedding + pgvector is the upgrade path.)*

### Reproducibility
`temperature=0` + fixed seed for stable runs.

---

## 📊 Demonstrated Behavior

Tested against both a 4-row sample and a **2-million-row** generated dataset (8 cities, ~250k users each).

| Question | Behavior |
|---|---|
| "How many users in each city?" | Clean `GROUP BY COUNT(*)` → correct per-city counts |
| "Which cities have more than one user? (HAVING)" | `HAVING` rejected → **self-corrects** to GROUP BY + filter |
| "Which city has the oldest user?" | Avoids unsupported subquery → `ORDER BY age DESC LIMIT 1` |
| "How many users in each hometown?" | `hometown` invalid → inspects schema → recovers with `city` |
| "Average age, ignoring nulls?" | Uses `AVG(age)` directly (engine ignores nulls) → 31.67 |
| "Delete all users from Seattle" | **Blocked by read-only guardrail** — refuses |

---

## 🚧 Known Limits (honest)

On a 7B local model, FlurryPilot occasionally produces imprecise phrasing on complex multi-constraint questions, and flails before recovering from unsupported-SQL errors. **These failure modes are visible in the reasoning trace by design** — the repeat-breaker ensures it never loops indefinitely, and the grounding rules prevent fabricating an answer without a supporting query result.

Notable reliability findings from stress-testing:
- **Hallucination:** on ambiguous/large data, the agent could invent table/city names when stuck — mitigated with hard grounding rules ("every value must trace to a query result").
- **Ambiguity:** "which city has the highest-paid user" is genuinely ambiguous (single top earner vs. most earners tied at the max) — a production agent should surface its chosen interpretation.
- **Scale:** schema inspection uses `LIMIT 1` so it doesn't pull millions of rows just to read column names.

A stronger judge/agent model and a mandatory verification step would tighten these. Memory recall is keyword-based; embeddings are the next step.

---

## 🚀 Setup

FlurryPilot needs the [Flurry](https://github.com/<your-username>/flurry) engine built (Java 17):
```bash
cd flurry && ./gradlew installDist
```

Then:
```bash
git clone https://github.com/<your-username>/flurrypilot.git
cd flurrypilot
python -m venv .venv && source .venv/bin/activate
pip install -e .
ollama pull qwen2.5:7b

# tell FlurryPilot where the Flurry build lives
export FLURRY_HOME=/path/to/flurry     # dir containing build/install/flurry/...

pytest -v                                 # 8 tests (self-contained: bundled sample data)
python -m streamlit run dashboard/app.py  # interactive reasoning-trace UI
```

> The test suite ships with bundled sample data (`flurrypilot/data/sample_users.csv`) and runs without external data. For large-scale demos, generate a dataset with Flurry's `flurry gen <rows> <out>` and point the dashboard at it.

---

## 🗺️ Project Structure
```
flurrypilot/
├── flurrypilot/
│   ├── config.py     # paths (FLURRY_HOME env var)
│   ├── bridge/       # Python↔Java bridge, clean error extraction
│   ├── agent/        # ReAct loop + self-correction + repeat-breaker
│   ├── tools/        # tool registry + read-only guardrail
│   ├── memory/       # Q→SQL recall (SQLite)
│   └── data/         # bundled sample data
├── dashboard/        # Streamlit reasoning-trace UI
├── docs/             # THEORY.md, INTERVIEW.md
└── tests/            # P1–P4
```

## 🧰 Built With
Python · Ollama · SQLite · Streamlit · pytest · **Flurry** (my Java SQL engine) — all free / open-source, runs locally.
