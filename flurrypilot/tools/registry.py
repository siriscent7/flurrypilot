from flurrypilot.bridge.flurry import FlurryBridge
from flurrypilot.tools.guardrail import check_read_only


class Tools:
    def __init__(self, bridge: FlurryBridge):
        self.bridge = bridge

    def inspect_schema(self) -> str:
        out = []
        for table, csv in self.bridge.tables.items():
            r = self.bridge.run_sql(f"SELECT * FROM {table}")
            cols = list(r.rows[0].keys()) if r.rows else ["(unknown)"]
            out.append(f"Table '{table}': columns = {cols}")
        return "\n".join(out)

    def run_sql(self, sql: str) -> str:
        allowed, reason = check_read_only(sql)      # ← guardrail
        if not allowed:
            return f"BLOCKED: {reason}"
        r = self.bridge.run_sql(sql)
        if not r.ok:
            return f"ERROR: {r.error}"
        preview = r.rows[:10]
        return f"OK ({len(r.rows)} rows). Plan:\n{r.plan}\nRows: {preview}"

    def validate_sql(self, sql: str) -> str:
        r = self.bridge.validate(sql)
        return "VALID" if r.ok else f"INVALID: {r.error}"