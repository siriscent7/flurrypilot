import re

# Statements the agent must never execute.
FORBIDDEN = [
    r"\bDROP\b", r"\bDELETE\b", r"\bTRUNCATE\b", r"\bUPDATE\b",
    r"\bINSERT\b", r"\bALTER\b", r"\bCREATE\b", r"\bREPLACE\b",
]
COMPILED = [re.compile(p, re.IGNORECASE) for p in FORBIDDEN]


def check_read_only(sql: str) -> tuple[bool, str]:
    """Returns (allowed, reason). Only SELECT-style queries pass."""
    stripped = sql.strip()
    # must start with SELECT (or a comment/whitespace then SELECT)
    if not re.match(r"^\s*SELECT\b", stripped, re.IGNORECASE):
        return False, "only SELECT queries are permitted"
    for pat in COMPILED:
        if pat.search(stripped):
            return False, f"destructive keyword blocked: {pat.pattern.strip(chr(92)+'b')}"
    return True, "ok"