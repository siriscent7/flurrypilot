import json
import ollama
from flurrypilot.tools.registry import Tools

SYSTEM = """You are FlurryPilot, an agent that answers questions about data by \
querying a SQL engine. You work step by step using tools.

AVAILABLE TOOLS:
- inspect_schema()   : list tables and their columns. Call this FIRST.
- validate_sql(sql)  : check SQL syntax WITHOUT running it (cheap pre-check).
- run_sql(sql)       : execute SQL and get results.

ENGINE LIMITATIONS (this SQL engine is minimal):
- HAVING is NOT supported.
- Subqueries (SELECT inside SELECT / FROM (SELECT ...)) are NOT supported.
- To answer "how many" or "more than N per group" questions, run exactly:
    SELECT <group_col>, COUNT(*) AS n FROM <table> GROUP BY <group_col>
  then read the 'n' values from the results and filter/interpret them YOURSELF.

SELF-CORRECTION (important):
- If an observation starts with "ERROR:" or "INVALID:", the query FAILED. Read \
the message, diagnose it, and change your approach.
  * "No such column in row: X" -> wrong column name; inspect_schema and fix it.
  * "...('HAVING')" -> remove HAVING; use the COUNT(*) AS n pattern above.
  * "unexpected token SELECT" -> remove the subquery; use a single flat query.
- NEVER send the same query twice. If a query failed, your next query MUST be \
different.

ANSWERING:
- Before final_answer, you MUST have a successful run_sql result that INCLUDES \
the numbers your answer depends on (e.g. a COUNT(*) column). Do NOT guess counts.
- For final_answer, "input" is the ACTUAL answer in plain English \
(e.g. "Only San Jose has more than one user (2 users)"), NOT a SQL query.

FORMAT:
- Respond with ONE json object per step, nothing else:
  {"thought": "...", "action": "inspect_schema|validate_sql|run_sql|final_answer", "input": "<sql or answer>"}
- Only write SELECT queries.
"""


class FlurryPilot:
    def __init__(self, tools: Tools, model: str = "qwen2.5:7b",
                 max_steps: int = 8, memory=None):          # ← memory param added
        self.tools = tools
        self.model = model
        self.max_steps = max_steps
        self.memory = memory
        self.options = {"temperature": 0.0, "seed": 42}

    def run(self, question: str, verbose: bool = True) -> dict:
        messages = [{"role": "system", "content": SYSTEM}]

        # --- MEMORY: inject similar past Q->SQL as hints ---
        if self.memory:
            similar = self.memory.recall_similar(question)
            if similar:
                hint = "Similar past questions and the SQL that worked:\n" + \
                    "\n".join(f'- Q: "{q}" -> SQL: {s}' for q, s in similar)
                messages.append({"role": "user", "content": hint})
                if verbose:
                    print(f"  💡 recalled {len(similar)} past example(s)")

        messages.append({"role": "user", "content": f"Question: {question}"})
        trace = []
        corrections = 0
        last_error = False
        last_good_sql = None
        seen_sql = set()

        for step in range(self.max_steps):
            resp = ollama.chat(model=self.model, messages=messages,
                               options=self.options, format="json")
            content = resp["message"]["content"]
            try:
                action = json.loads(content)
            except json.JSONDecodeError:
                messages.append({"role": "user",
                                 "content": "Respond with ONE valid JSON object only."})
                continue

            thought = action.get("thought", "")
            act = action.get("action", "")
            inp = action.get("input", "")

            if last_error and act in ("run_sql", "inspect_schema", "validate_sql"):
                corrections += 1

            if verbose:
                print(f"\n  step {step+1} | thought: {thought[:80]}")
                print(f"           | action: {act}  input: {str(inp)[:80]}")

            # --- final answer: learn from the last good SQL, then return ---
            if act == "final_answer":
                if self.memory and last_good_sql:
                    self.memory.remember(question, last_good_sql)
                trace.append({"step": step+1, "action": act, "answer": inp})
                return {"answer": inp, "trace": trace, "steps": step+1,
                        "corrections": corrections}

            # --- code-level repeat breaker ---
            if act in ("run_sql", "validate_sql"):
                norm = " ".join(str(inp).split()).lower()
                if norm in seen_sql:
                    obs = ("REPEAT: you already tried this exact query and it did "
                           "not help. Try a DIFFERENT query (use the COUNT(*) AS n "
                           "pattern) or give final_answer from a previous result.")
                    last_error = True
                    if verbose:
                        print(f"           | observation: {obs[:110]}  🔁 REPEAT")
                    trace.append({"step": step+1, "thought": thought, "action": act,
                                  "input": inp, "observation": obs, "was_error": True})
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": f"Observation: {obs}"})
                    continue
                seen_sql.add(norm)

            # --- dispatch tool (sets obs) ---
            if act == "inspect_schema":
                obs = self.tools.inspect_schema()
            elif act == "validate_sql":
                obs = self.tools.validate_sql(inp)
            elif act == "run_sql":
                obs = self.tools.run_sql(inp)
            else:
                obs = f"Unknown action '{act}'. Use inspect_schema, validate_sql, run_sql, or final_answer."

            # --- capture last successful SQL (AFTER obs is set) ---
            if act == "run_sql" and obs.startswith("OK"):
                last_good_sql = inp

            last_error = obs.strip().startswith(("ERROR:", "INVALID:", "REPEAT:"))

            if verbose:
                flag = "  🔴 ERROR" if last_error else ""
                print(f"           | observation: {obs[:110]}{flag}")

            trace.append({"step": step+1, "thought": thought, "action": act,
                          "input": inp, "observation": obs, "was_error": last_error})
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"Observation: {obs}"})

        return {"answer": "(gave up: max steps reached)", "trace": trace,
                "steps": self.max_steps, "corrections": corrections}