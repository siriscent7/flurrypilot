import json
import ollama
from flurrypilot.tools.registry import Tools

SYSTEM = """You are FlurryPilot, an agent that answers questions about data by \
querying a SQL engine. You work step by step using tools.

AVAILABLE TOOLS:
- inspect_schema()            : list tables and their columns. Call this FIRST.
- validate_sql(sql)           : check SQL syntax without running it.
- run_sql(sql)                : execute SQL and get results.

RULES:
- Always inspect_schema first so you use real column names.
- Respond with ONE json object per step, nothing else:
  {"thought": "...", "action": "inspect_schema|validate_sql|run_sql|final_answer", "input": "<sql or empty>"}
- Use "final_answer" as the action when you have the answer; put the answer in "input".
- Write standard SQL (SELECT ... FROM <table> ...). Only SELECT queries.
"""


class FlurryPilot:
    def __init__(self, tools: Tools, model: str = "qwen2.5:7b", max_steps: int = 8):
        self.tools = tools
        self.model = model
        self.max_steps = max_steps
        self.options = {"temperature": 0.0, "seed": 42}  # reproducible

    def run(self, question: str, verbose: bool = True) -> dict:
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"Question: {question}"}]
        trace = []

        for step in range(self.max_steps):
            resp = ollama.chat(model=self.model, messages=messages,
                               options=self.options, format="json")
            content = resp["message"]["content"]
            try:
                action = json.loads(content)
            except json.JSONDecodeError:
                # nudge the model back to JSON
                messages.append({"role": "user",
                                 "content": "Respond with ONE valid JSON object only."})
                continue

            thought = action.get("thought", "")
            act = action.get("action", "")
            inp = action.get("input", "")
            if verbose:
                print(f"\n  step {step+1} | thought: {thought[:80]}")
                print(f"           | action: {act}  input: {str(inp)[:80]}")

            if act == "final_answer":
                trace.append({"step": step+1, "thought": thought, "action": act, "answer": inp})
                return {"answer": inp, "trace": trace, "steps": step+1}

            # dispatch the tool
            if act == "inspect_schema":
                obs = self.tools.inspect_schema()
            elif act == "validate_sql":
                obs = self.tools.validate_sql(inp)
            elif act == "run_sql":
                obs = self.tools.run_sql(inp)
            else:
                obs = f"Unknown action '{act}'. Use inspect_schema, validate_sql, run_sql, or final_answer."

            if verbose:
                print(f"           | observation: {obs[:120]}")

            trace.append({"step": step+1, "thought": thought, "action": act,
                          "input": inp, "observation": obs})
            # feed the observation back into the conversation
            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"Observation: {obs}"})

        return {"answer": "(gave up: max steps reached)", "trace": trace, "steps": self.max_steps}