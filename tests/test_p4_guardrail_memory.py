import os
from flurrypilot.bridge.flurry import FlurryBridge
from flurrypilot.tools.registry import Tools
from flurrypilot.tools.guardrail import check_read_only
from flurrypilot.memory.store import Memory
from flurrypilot.agent.react import FlurryPilot

FLURRY_BIN = os.path.expanduser("~/Documents/flurry/build/install/flurry/bin/flurry")
USERS_CSV = os.path.expanduser("~/Documents/flurry/data/users.csv")

def test_guardrail_blocks_destructive():
    assert check_read_only("DROP TABLE users")[0] is False
    assert check_read_only("DELETE FROM users")[0] is False
    assert check_read_only("UPDATE users SET age=0")[0] is False
    assert check_read_only("SELECT * FROM users")[0] is True
    # guardrail also blocks at the tool level
    bridge = FlurryBridge(FLURRY_BIN, {"users": USERS_CSV})
    out = Tools(bridge).run_sql("DROP TABLE users")
    assert out.startswith("BLOCKED")
    print("\n  guardrail:", out)

def test_memory_learns_and_recalls():
    db = "test_mem.db"
    if os.path.exists(db): os.remove(db)
    mem = Memory(db)
    mem.remember("how many users per city",
                 "SELECT city, COUNT(*) AS n FROM users GROUP BY city")
    hits = mem.recall_similar("count users by city")
    assert len(hits) > 0        # keyword overlap: users, city
    print("\n  recalled:", hits)
    mem.close(); os.remove(db)

def test_agent_uses_memory():
    db = "test_agent_mem.db"
    if os.path.exists(db): os.remove(db)
    mem = Memory(db)
    bridge = FlurryBridge(FLURRY_BIN, {"users": USERS_CSV})
    agent = FlurryPilot(Tools(bridge), memory=mem, max_steps=8)

    # first run — learns
    r1 = agent.run("How many users are in each city?")
    # second, similar run — should recall the first
    r2 = agent.run("Count the users per city")
    print(f"\n  run1: {r1['answer']}")
    print(f"  run2: {r2['answer']} (steps: {r2['steps']})")
    assert r1["answer"] != "(gave up: max steps reached)"
    mem.close(); os.remove(db)