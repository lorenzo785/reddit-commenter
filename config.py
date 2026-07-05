"""Centralized configuration.

Loads credentials from the environment (.env) and defines all tunable
settings in one place: target subreddit, theme keywords, polling range,
and the DRY_RUN safety flag.

Nothing else in the project should read os.environ directly — import
`settings` from here instead.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load .env once, at import time. Real env vars always win over the file.
load_dotenv(override=False)


def _env(name: str, default: str | None = None, *, required: bool = False) -> str:
    val = os.getenv(name, default)
    if required and (val is None or val.strip() == ""):
        raise RuntimeError(
            f"Missing required env var {name!r}. "
            f"Copy .env.example to .env and fill it in."
        )
    return val or ""


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw not in (None, "") else default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw in (None, ""):
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class RedditCredentials:
    client_id: str
    client_secret: str
    username: str
    password: str
    user_agent: str


@dataclass(frozen=True)
class Settings:
    # --- Auth ---
    creds: RedditCredentials

    # --- OAuth scopes we intend to use (documentation + guardrail) ---
    # Minimal on purpose: read (fetch posts) + identity (who am I).
    # We do NOT request submit/edit/history until posting is built.
    oauth_scopes: tuple[str, ...] = ("read", "identity")

    # --- Discovery target ---
    subreddit: str = "sweden"

    # Theme keywords — matched case-insensitively against title + selftext.
    # Skewed toward "someone asking for help" or "someone venting", which
    # are the posts we most want to engage with.
    keywords: tuple[str, ...] = (
        # help-seeking
        "help", "hjälp", "advice", "råd", "question", "fråga", "recommend",
        "rekommend", "how do i", "hur gör man", "does anyone", "någon som",
        "looking for", "letar efter", "struggling", "kämpar",
        # venting / emotional
        "rant", "vent", "frustrated", "frustrerad", "tired of", "trött på",
        "anxious", "orolig", "lonely", "ensam", "depressed", "deppig",
    )

    # How many newest posts to scan per polling cycle.
    fetch_limit: int = 25

    # --- Human-like polling jitter (seconds) ---
    poll_min_seconds: int = 60
    poll_max_seconds: int = 180

    # --- Safety ---
    # True = never write to Reddit. This step has NO write code at all;
    # the flag exists so downstream code can hard-gate on it later.
    dry_run: bool = True

    # --- Files ---
    seen_ids_path: str = "seen_ids.json"
    log_dir: str = "logs"

    def scopes_str(self) -> str:
        return " ".join(self.oauth_scopes)


def load_settings() -> Settings:
    creds = RedditCredentials(
        client_id=_env("REDDIT_CLIENT_ID", required=True),
        client_secret=_env("REDDIT_CLIENT_SECRET", required=True),
        username=_env("REDDIT_USERNAME", required=True),
        password=_env("REDDIT_PASSWORD", required=True),
        user_agent=_env("REDDIT_USER_AGENT", required=True),
    )
    return Settings(
        creds=creds,
        subreddit=_env("REDDIT_SUBREDDIT", "sweden"),
        fetch_limit=_env_int("FETCH_LIMIT", 25),
        poll_min_seconds=_env_int("POLL_MIN_SECONDS", 60),
        poll_max_seconds=_env_int("POLL_MAX_SECONDS", 180),
        dry_run=_env_bool("DRY_RUN", True),
    )


# Import-time singleton for convenience. Credentials are validated eagerly
# so misconfiguration fails fast and loudly.
settings = load_settings()
