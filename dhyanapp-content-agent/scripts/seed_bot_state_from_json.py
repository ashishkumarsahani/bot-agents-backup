"""One-time seed: legacy generator state JSON files -> Mongo `bot_config`.

The content generators now keep their state in `dhyanapp.bot_config`
(`_id: "<name>_state"`, field `state`; see bot_state.py) and the agent
enable switches in `_id: "agents_enabled"` (field `agents`; see check_agent.py).
This copies the JSON files from a checkout into those docs, but ONLY where
Mongo has no state yet — it never overwrites what a generator already wrote.

Run it at cutover on the host that holds the most recent JSON state (the
MacBook), BEFORE that checkout is hard-reset to a commit that untracks the
JSON files (the reset deletes them from the working tree):

    python scripts/seed_bot_state_from_json.py --dir /Users/epilepto/bot_agents/dhyanapp-content-agent          # dry-run
    python scripts/seed_bot_state_from_json.py --dir /Users/epilepto/bot_agents/dhyanapp-content-agent --apply  # write
"""

import argparse
import json
import os
import socket
import sys
from datetime import datetime, timezone
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

MONGODB_URI = os.getenv(
    "MONGODB_URI",
    "mongodb://dhyanadmin:Dhyan%40Mongo2026!@localhost:27017/dhyanapp?authSource=admin&replicaSet=rs0",
)
DB_NAME = "dhyanapp"
CONFIG_COLL = "bot_config"
AGENT_DIR = Path(__file__).resolve().parent.parent

# legacy file -> bot_state name (doc _id = "<name>_state")
STATE_FILES = {
    "magazine_article_state.json": "magazine_article",
    "gita_post_state.json": "gita_post",
    "scripture_post_state.json": "scripture_post",
    "rotation_state.json": "persona_post_rotation",
    "quote_rotation_state.json": "persona_quote_rotation",
}
ENABLED_FILE = "agents_enabled.json"
ENABLED_DOC_ID = "agents_enabled"


def _insert_if_absent(coll, doc_id: str, field: str, value: dict, source: Path, apply: bool) -> str:
    existing = coll.find_one({"_id": doc_id}, {field: 1})
    if existing and field in existing:
        return "exists, skipped"
    if not apply:
        return "would seed"
    try:
        # Filter on the field's absence so a concurrent writer can't be clobbered.
        coll.update_one(
            {"_id": doc_id, field: {"$exists": False}},
            {"$set": {
                field: value,
                "updated_at": datetime.now(timezone.utc),
                "updated_by": socket.gethostname(),
                "seeded_from": str(source),
            }},
            upsert=True,
        )
        return "seeded"
    except DuplicateKeyError:
        return "exists, skipped"


def seed(agent_dir: Path, apply: bool) -> int:
    coll = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=5000)[DB_NAME][CONFIG_COLL]
    jobs = [(f, f"{name}_state", "state") for f, name in STATE_FILES.items()]
    jobs.append((ENABLED_FILE, ENABLED_DOC_ID, "agents"))
    failures = 0
    for fname, doc_id, field in jobs:
        path = agent_dir / fname
        if not path.is_file():
            print(f"{fname:30} -> {doc_id:32} missing file, skipped")
            continue
        try:
            with open(path) as f:
                value = json.load(f)
            if not isinstance(value, dict):
                raise ValueError("top-level JSON is not an object")
        except Exception as e:
            print(f"{fname:30} -> {doc_id:32} unreadable ({e}), skipped")
            failures += 1
            continue
        result = _insert_if_absent(coll, doc_id, field, value, path, apply)
        summary = value.get("last_date", "") if field == "state" else f"{len(value)} agents"
        print(f"{fname:30} -> {doc_id:32} {result}  {summary or ''}")
    if not apply:
        print("\nDry run. Re-run with --apply to write.")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=AGENT_DIR,
                        help=f"content-agent checkout holding the JSON files (default {AGENT_DIR})")
    parser.add_argument("--apply", action="store_true", help="write to Mongo (default: dry-run)")
    args = parser.parse_args()
    return seed(args.dir.resolve(), args.apply)


if __name__ == "__main__":
    sys.exit(main())
