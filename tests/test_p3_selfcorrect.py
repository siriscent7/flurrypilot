import os
from flurrypilot.bridge.flurry import FlurryBridge
from flurrypilot.tools.registry import Tools
from flurrypilot.agent.react import FlurryPilot

FLURRY_BIN = os.path.expanduser("~/Documents/flurry/build/install/flurry/bin/flurry")
USERS_CSV = os.path.expanduser("~/Documents/flurry/data/users.csv")

def test_agent_recovers_from_unsupported_sql():
    bridge = FlurryBridge(FLURRY_BIN, {"users": USERS_CSV})
    agent = FlurryPilot(Tools(bridge), model="qwen2.5:7b", max_steps=10)

    # "more than one" tempts HAVING (unsupported by Flurry) -> forces recovery
    result = agent.run("Which cities have more than one user? Use a HAVING clause.")

    print(f"\n  === FINAL ANSWER ===\n  {result['answer']}")
    print(f"  steps: {result['steps']}, corrections: {result['corrections']}")
    errors_hit = sum(1 for t in result["trace"] if t.get("was_error"))
    print(f"  errors encountered: {errors_hit}")

    assert result["answer"] != "(gave up: max steps reached)"
    assert "select" not in result["answer"].lower()[:10]
    if errors_hit > 0:
        print("  ✅ agent hit an unsupported-SQL error and recovered")