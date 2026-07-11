import os
import pytest
from flurrypilot.bridge.flurry import FlurryBridge

# EDIT this to your absolute Flurry path:
FLURRY_BIN = os.path.expanduser("~/Documents/flurry/build/install/flurry/bin/flurry")
USERS_CSV = os.path.expanduser("~/Documents/flurry/data/users.csv")

@pytest.fixture
def bridge():
    return FlurryBridge(FLURRY_BIN, {"users": USERS_CSV})

def test_good_query_returns_rows(bridge):
    r = bridge.run_sql("SELECT city, COUNT(*) AS n FROM users GROUP BY city")
    assert r.ok
    assert len(r.rows) > 0
    assert "city" in r.rows[0] and "n" in r.rows[0]
    print("\n  rows:", r.rows)
    print("  plan:", r.plan)

def test_bad_column_returns_clean_error(bridge):
    r = bridge.run_sql("SELECT nonexistent FROM users")
    assert not r.ok
    assert r.error == "No such column in row: nonexistent"      # exact clean msg
    print("\n  clean error:", r.error)

def test_syntax_error_is_clean(bridge):
    r = bridge.run_sql("SELCT * FROM users")
    assert not r.ok
    assert r.error.startswith("Parse error at position 0")      # no java prefix
    assert "thread" not in r.error and "java" not in r.error.lower()
    print("\n  clean error:", r.error)