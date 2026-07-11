import os
from flurrypilot.bridge.flurry import FlurryBridge
from flurrypilot.tools.registry import Tools
from flurrypilot.agent.react import FlurryPilot

FLURRY_BIN = os.path.expanduser("~/Documents/flurry/build/install/flurry/bin/flurry")
USERS_CSV = os.path.expanduser("~/Documents/flurry/data/users.csv")

def test_agent_answers_nl_question():
    bridge = FlurryBridge(FLURRY_BIN, {"users": USERS_CSV})
    agent = FlurryPilot(Tools(bridge), model="qwen2.5:7b")

    result = agent.run("Which city has the most users?")

    print(f"\n  === FINAL ANSWER ===\n  {result['answer']}")
    print(f"  (in {result['steps']} steps)")

    # the agent must have actually queried Flurry at some point
    used_sql = any(t.get("action") == "run_sql" for t in result["trace"])
    assert used_sql, "agent never ran a SQL query"
    assert result["answer"] != "(gave up: max steps reached)"