from __future__ import annotations
import subprocess
import re
from dataclasses import dataclass, field


@dataclass
class QueryResult:
    ok: bool
    rows: list[dict] = field(default_factory=list)
    plan: str = ""
    error: str = ""          # clean, LLM-readable message (no stack trace)
    raw: str = ""            # full stdout+stderr, for debugging


class FlurryBridge:
    def __init__(self, flurry_bin: str, tables: dict[str, str]):
        """
        flurry_bin: path to ./build/install/flurry/bin/flurry
        tables: {table_name: csv_path} — the datasets available to query
        """
        self.flurry_bin = flurry_bin
        self.tables = tables

    # --- public tools ---
    def run_sql(self, sql: str) -> QueryResult:
        names = list(self.tables.items())
        if len(names) == 1:
            (t, csv), = names
            cmd = [self.flurry_bin, "query", t, csv, sql]
        elif len(names) == 2:
            (t1, c1), (t2, c2) = names
            cmd = [self.flurry_bin, "query2", t1, c1, t2, c2, sql]
        else:
            return QueryResult(ok=False, error="bridge supports 1 or 2 tables only")
        return self._run(cmd, sql)

    def explain(self, sql: str) -> QueryResult:
        (t, csv), = list(self.tables.items())[:1]
        return self._run([self.flurry_bin, "explain", t, csv, sql], sql)

    def validate(self, sql: str) -> QueryResult:
        """Cheap syntax pre-flight via `parse` (no execution)."""
        return self._run([self.flurry_bin, "parse", sql], sql)

    # --- internals ---
    def _run(self, cmd: list[str], sql: str) -> QueryResult:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        raw = proc.stdout + proc.stderr
        if proc.returncode != 0:
            return QueryResult(ok=False,
                               error=self._extract_error(proc.stderr or proc.stdout),
                               plan=self._extract_plan(proc.stdout),
                               raw=raw)
        return QueryResult(ok=True,
                           rows=self._parse_rows(proc.stdout),
                           plan=self._extract_plan(proc.stdout),
                           raw=raw)

    @staticmethod
    def _extract_error(text: str) -> str:
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("at ") or not line:
                continue                       # skip stack frames / blanks
            # Match the LAST '<SomethingException>: <message>' on the line.
            # Handles 'Exception in thread "main" com.x.YException: real msg'
            m = re.findall(r"[A-Za-z0-9_.]*Exception:\s*(.*)$", line)
            if m:
                return m[-1].strip()           # last match = the real message
        # fallback: first non-frame line
        for line in text.splitlines():
            if line.strip() and not line.strip().startswith("at "):
                return line.strip()
        return "unknown error"

    @staticmethod
    def _extract_plan(stdout: str) -> str:
        m = re.search(r"--- Optimized Plan ---\n(.*?)(?:\n--- |\Z)", stdout, re.DOTALL)
        return m.group(1).strip() if m else ""

    @staticmethod
    def _parse_rows(stdout: str) -> list[dict]:
        """Parse the '--- Results (N rows) ---' block of '{col=val, ...}' lines."""
        m = re.search(r"--- Results \(\d+ rows?\) ---\n(.*)", stdout, re.DOTALL)
        if not m:
            return []
        rows = []
        for line in m.group(1).splitlines():
            line = line.strip()
            if not (line.startswith("{") and line.endswith("}")):
                continue
            inner = line[1:-1]                       # strip { }
            row = {}
            for pair in inner.split(", "):
                if "=" in pair:
                    k, v = pair.split("=", 1)
                    row[k.strip()] = v.strip()
            rows.append(row)
        return rows