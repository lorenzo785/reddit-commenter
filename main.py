"""Main loop: authenticate, then poll → filter → report, forever.

DRY_RUN is True and there is NO code path that writes to Reddit. Matches are
printed to the console and appended to logs/discovery.jsonl for review.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone

from config import settings
from discovery import Match, SeenStore, discover_once
from rate_limiter import HumanJitter
from reddit_client import build_reddit, verify_auth


def _setup_logging(log_dir: str) -> None:
    os.makedirs(log_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(os.path.join(log_dir, "app.log"),
                                encoding="utf-8"),
        ],
    )


logger = logging.getLogger("main")


def _log_match(log_dir: str, match: Match) -> None:
    """Append a match as one JSON line for later review."""
    record = {
        "found_at": datetime.now(timezone.utc).isoformat(),
        "post_id": match.post_id,
        "title": match.title,
        "url": match.url,
        "keyword": match.keyword,
        "created_utc_iso": match.created_iso,
    }
    path = os.path.join(log_dir, "discovery.jsonl")
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _report(match: Match) -> None:
    logger.info(
        "MATCH r/%s | id=%s | kw=%r | %s | %s",
        settings.subreddit, match.post_id, match.keyword,
        match.title[:80], match.url,
    )


def run() -> None:
    _setup_logging(settings.log_dir)

    mode = "DRY_RUN (no writes)" if settings.dry_run else "LIVE"
    logger.info("Starting reddit-commenter [%s]", mode)
    logger.info("Target: r/%s | scopes: %s | poll: %d-%ds",
                settings.subreddit, settings.scopes_str(),
                settings.poll_min_seconds, settings.poll_max_seconds)

    reddit = build_reddit(settings)
    username = verify_auth(reddit)
    logger.info("OK — running as /u/%s", username)

    seen = SeenStore(settings.seen_ids_path)
    jitter = HumanJitter(settings.poll_min_seconds, settings.poll_max_seconds)

    try:
        while True:
            try:
                matches = discover_once(reddit, settings, seen)
            except Exception:  # noqa: BLE001 — keep the loop alive
                logger.exception("Poll cycle failed; will retry after delay")
                matches = []

            if matches:
                logger.info("Found %d new on-theme post(s)", len(matches))
                for m in matches:
                    _report(m)
                    _log_match(settings.log_dir, m)
            else:
                logger.info("No new on-theme posts this cycle")

            jitter.wait()
    except KeyboardInterrupt:
        logger.info("Interrupted — shutting down cleanly")


if __name__ == "__main__":
    run()
