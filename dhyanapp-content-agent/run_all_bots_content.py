#!/usr/bin/env python3
"""Run ALL bots' community + reels scans in one process (python port of
the old run_all_bots_content.sh, for dhyan-triggers beat; twice daily).

Each bot processes its OWN channels; the generators have built-in dedup, so a
bot only publishes YouTube community posts / reels that appeared since its last
run. Each section is gated by check_agent (youtube-community-bot /
youtube-post-bot) and a failing bot never stops the rest.

    .venv/bin/python run_all_bots_content.py [--only community|reels] [--dry-run]

Exit code: 0 unless every attempted bot raised (a bot with nothing new to post
is not a failure).
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_agent import is_enabled  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("all-bots")

# Bots with community_channels / youtube_channels (same lists as the .sh).
COMMUNITY_BOTS = ["dhyani", "yogini", "jagdish", "rajesh_ray"]
REELS_BOTS = [
    "dhyani", "yogini", "rahul_dev", "rajesh_ray", "jagdish", "vidur",
    "subhasish_sahani", "sudhanjali_sahani",
]


def _scan(label: str, agent_id: str, make_generator, bots: list, dry_run: bool) -> tuple[int, int]:
    """Run make_generator().run(force_bot=bot) for each bot. Returns (attempted, errors)."""
    if not is_enabled(agent_id):
        logger.info(f"{label}: {agent_id} disabled, skipping")
        return 0, 0
    try:
        gen = make_generator()
    except Exception as e:
        logger.error(f"{label}: generator init failed: {e}", exc_info=True)
        return len(bots), len(bots)
    errors = 0
    for bot in bots:
        logger.info(f"{label} scan: {bot}")
        try:
            result = gen.run(force_bot=bot, dry_run=dry_run)
            logger.info(f"{label} {bot}: {'OK: ' + str(result) if result else 'no post created'}")
        except Exception as e:
            errors += 1
            logger.error(f"{label} {bot}: failed: {e}", exc_info=True)
    return len(bots), errors


def _community_generator():
    from youtube_community_post_generator import YouTubeCommunityPostGenerator
    return YouTubeCommunityPostGenerator()


def _reels_generator():
    from youtube_post_generator import YouTubePostGenerator
    return YouTubePostGenerator()


def main() -> int:
    parser = argparse.ArgumentParser(description="All-bots YouTube community + reels scan")
    parser.add_argument("--only", choices=["community", "reels"], help="run just one section")
    parser.add_argument("--dry-run", action="store_true", help="pass dry_run to the generators")
    args = parser.parse_args()

    logger.info("=== All-bots dual run starting ===")
    attempted = errors = 0
    if args.only in (None, "community"):
        a, e = _scan("community", "youtube-community-bot", _community_generator,
                     COMMUNITY_BOTS, args.dry_run)
        attempted, errors = attempted + a, errors + e
    if args.only in (None, "reels"):
        a, e = _scan("reels", "youtube-post-bot", _reels_generator, REELS_BOTS, args.dry_run)
        attempted, errors = attempted + a, errors + e
    logger.info(f"=== All-bots dual run complete: {attempted} scans, {errors} errors ===")
    return 1 if attempted and errors == attempted else 0


if __name__ == "__main__":
    sys.exit(main())
