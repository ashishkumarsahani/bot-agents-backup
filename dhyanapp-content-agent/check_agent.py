#!/usr/bin/env python3
"""Exit 0 if agent is enabled, 1 if disabled. Used by the runners.

Enablement lives in Mongo `dhyanapp.bot_config` / `_id: "agents_enabled"`
(`{"agents": {"<agent-id>": true|false, ...}}`), so every host sees the same
switches. agents_enabled.json beside this script is only the fallback when
Mongo is unreachable or the doc doesn't exist yet (seed it with
`scripts/seed_bot_state_from_json.py`). Unknown agents fail open (enabled).

No replica-set-primary check here: dhyan-triggers only fires on the primary.
"""

import json
import sys
from pathlib import Path

STATE_FILE = Path(__file__).parent / "agents_enabled.json"
ENABLED_DOC_ID = "agents_enabled"


def _load_from_mongo() -> dict | None:
    try:
        from bot_personas_store import CONFIG_COLL, _db
        doc = _db()[CONFIG_COLL].find_one({"_id": ENABLED_DOC_ID})
        if doc and isinstance(doc.get("agents"), dict):
            return doc["agents"]
    except Exception as e:
        print(f"[check_agent] Mongo lookup failed, falling back to {STATE_FILE.name}: {e}",
              file=sys.stderr)
    return None


def _load_from_file() -> dict:
    try:
        if STATE_FILE.exists():
            with open(STATE_FILE, "r") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def is_enabled(agent_id: str) -> bool:
    agents = _load_from_mongo()
    if agents is None:
        agents = _load_from_file()
    return bool(agents.get(agent_id, True))


def main():
    if len(sys.argv) < 2:
        print("Usage: check_agent.py <agent_id>")
        sys.exit(2)
    sys.exit(0 if is_enabled(sys.argv[1]) else 1)


if __name__ == "__main__":
    main()
