#!/usr/bin/env python3
"""Enablement-gated entry point for scheduled content jobs (dhyan-triggers beat).

    .venv/bin/python run_agent.py <agent-id> <script.py> [args...]

Exits 0 without running when check_agent says <agent-id> is disabled
(Mongo bot_config/_id=agents_enabled, JSON fallback); otherwise replaces this
process with `<this python> <script.py> [args...]`, so the job's exit code,
signals and timeouts are the script's own. Run with cwd = this directory.

Replaces the per-job run_*.sh wrappers and run_on_primary.sh: dhyan-triggers
only fires on the Mongo PRIMARY, so there is no primary check here.
"""

import os
import socket
import sys
from datetime import datetime
from pathlib import Path

AGENT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AGENT_DIR))

from check_agent import is_enabled  # noqa: E402


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: run_agent.py <agent-id> <script.py> [args...]")
        return 2
    agent_id, script, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not is_enabled(agent_id):
        print(f"[{stamp}] {agent_id}: disabled, skipping.", flush=True)
        return 0
    script_path = AGENT_DIR / script
    print(f"[{stamp}] {agent_id}: running {script} {' '.join(args)} on {socket.gethostname()}",
          flush=True)
    os.chdir(AGENT_DIR)
    os.execv(sys.executable, [sys.executable, str(script_path), *args])


if __name__ == "__main__":
    sys.exit(main())
