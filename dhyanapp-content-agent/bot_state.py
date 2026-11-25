"""MongoDB-backed generator state + per-day claims.

Generator state used to live in `<name>_state.json` beside each script, which
only worked while one fixed host ran the generators. The generators now run on
whichever host holds the Mongo replica-set PRIMARY (dhyan-triggers beat), so the
state lives in `dhyanapp.bot_config` as one singleton doc per generator, the
same pattern youtube_post_generator.py uses for `youtube_post_state`:

    {_id: "<name>_state",
     state: {...the old JSON contents...},
     updated_at, updated_by,
     claimed_date, claimed_at, claimed_by}     # per-day claim (claim_day)

`state` and the claim fields are written with separate `$set`s, so saving
state never clobbers a claim and vice versa.

Seed the docs once from the legacy JSON files with
`scripts/seed_bot_state_from_json.py` (it never overwrites existing state).
"""

import socket
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from pymongo.errors import DuplicateKeyError

from bot_personas_store import CONFIG_COLL, _db

IST = ZoneInfo("Asia/Kolkata")
HOSTNAME = socket.gethostname()


def state_doc_id(name: str) -> str:
    return f"{name}_state"


def today_ist() -> str:
    """Today's date in IST (ISO). Host-TZ independent, so every host agrees."""
    return datetime.now(IST).date().isoformat()


class StateNotSeeded(RuntimeError):
    """Raised by load_state(required=True) when Mongo has no state for `name`."""


def load_state(name: str, default: Optional[dict] = None, required: bool = False) -> dict:
    """Return the stored state merged over `default`.

    Raises if Mongo is unreachable: running on default state and then saving
    it would wipe the real sequence position (e.g. restart the Gita at Ch1V1).
    With `required=True` it also raises StateNotSeeded when no state was ever
    saved, so a scheduled run can't silently start over before the one-time
    seed (scripts/seed_bot_state_from_json.py) has run.
    """
    doc = _db()[CONFIG_COLL].find_one({"_id": state_doc_id(name)}) or {}
    if required and "state" not in doc:
        raise StateNotSeeded(
            f"bot_config/{state_doc_id(name)} has no state; run "
            f"scripts/seed_bot_state_from_json.py (or --reset-state) first"
        )
    merged = dict(default or {})
    merged.update(doc.get("state") or {})
    return merged


def save_state(name: str, state: dict) -> None:
    _db()[CONFIG_COLL].update_one(
        {"_id": state_doc_id(name)},
        {"$set": {
            "state": state,
            "updated_at": datetime.now(timezone.utc),
            "updated_by": HOSTNAME,
        }},
        upsert=True,
    )


def claim_day(name: str, day: Optional[str] = None) -> bool:
    """Atomically claim `day` (default: today IST) for generator `name`.

    Returns True for exactly one caller per day across all hosts/processes:
    the filter only matches while `claimed_date != day`; if the doc already
    carries today's claim the upsert collides on `_id` (DuplicateKeyError).
    """
    day = day or today_ist()
    try:
        _db()[CONFIG_COLL].update_one(
            {"_id": state_doc_id(name), "claimed_date": {"$ne": day}},
            {"$set": {
                "claimed_date": day,
                "claimed_at": datetime.now(timezone.utc),
                "claimed_by": HOSTNAME,
            }},
            upsert=True,
        )
        return True
    except DuplicateKeyError:
        return False


def release_day(name: str, day: Optional[str] = None) -> None:
    """Drop our claim on `day` when nothing was published, so a retry can run."""
    day = day or today_ist()
    _db()[CONFIG_COLL].update_one(
        {"_id": state_doc_id(name), "claimed_date": day, "claimed_by": HOSTNAME},
        {"$unset": {"claimed_date": "", "claimed_at": "", "claimed_by": ""}},
    )
