"""Discovery: poll the target subreddit and surface on-theme posts.

This step ONLY finds and reports matches — it never comments. The theme
filter is deliberately isolated in `match_theme()` so it can later be
swapped for a smarter classifier (LLM, embeddings, …) without touching the
polling, dedup, or reporting code.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable

import praw

from config import Settings

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Theme filter (the swappable part)
# ─────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Match:
    post_id: str
    title: str
    url: str
    keyword: str
    created_utc: float

    @property
    def created_iso(self) -> str:
        return datetime.fromtimestamp(
            self.created_utc, tz=timezone.utc
        ).isoformat()


def match_theme(title: str, selftext: str, keywords: Iterable[str]) -> str | None:
    """Return the first matching keyword, or None.

    Case-insensitive substring match over title + selftext. This is the ONLY
    place theme logic lives — replace the body to upgrade the classifier and
    the rest of the pipeline keeps working, as long as it returns a short
    reason string (or None).
    """
    haystack = f"{title}\n{selftext}".lower()
    for kw in keywords:
        if kw.lower() in haystack:
            return kw
    return None


# ─────────────────────────────────────────────────────────────
# Dedup store (persisted so restarts don't re-report)
# ─────────────────────────────────────────────────────────────
class SeenStore:
    """Tracks already-processed post ids, persisted as JSON."""

    def __init__(self, path: str) -> None:
        self.path = path
        self._ids: set[str] = set()
        self._load()

    def _load(self) -> None:
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as fh:
                    self._ids = set(json.load(fh))
                logger.info("Loaded %d seen post ids", len(self._ids))
            except (json.JSONDecodeError, OSError) as exc:
                logger.warning("Could not read %s (%s); starting empty",
                               self.path, exc)

    def has(self, post_id: str) -> bool:
        return post_id in self._ids

    def add(self, post_id: str) -> None:
        self._ids.add(post_id)
        self._save()

    def _save(self) -> None:
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(sorted(self._ids), fh)
        os.replace(tmp, self.path)  # atomic on the same filesystem


# ─────────────────────────────────────────────────────────────
# Polling
# ─────────────────────────────────────────────────────────────
def discover_once(
    reddit: praw.Reddit,
    settings: Settings,
    seen: SeenStore,
) -> list[Match]:
    """Scan the newest posts once. Returns NEW on-theme matches.

    Does not comment, does not mutate Reddit. Newly matched (and newly seen)
    post ids are recorded in `seen` so they aren't reported again.
    """
    subreddit = reddit.subreddit(settings.subreddit)
    matches: list[Match] = []

    for post in subreddit.new(limit=settings.fetch_limit):
        if seen.has(post.id):
            continue

        keyword = match_theme(post.title or "", post.selftext or "",
                              settings.keywords)
        # Mark as seen regardless of match, so a non-matching post isn't
        # re-evaluated every cycle. (Edits after posting are out of scope.)
        seen.add(post.id)

        if keyword is None:
            continue

        matches.append(Match(
            post_id=post.id,
            title=post.title or "",
            url=f"https://www.reddit.com{post.permalink}",
            keyword=keyword,
            created_utc=float(post.created_utc),
        ))

    return matches
