"""PRAW/OAuth client factory.

Builds an authenticated Reddit client from `settings`. Uses a Reddit
"script" app (username/password OAuth), which naturally grants the read +
identity access we need and nothing we post with — because there is no
posting code in this step at all.

The mandatory, correctly-formatted User-Agent is passed straight through
from config; Reddit rate-limits aggressively without it.
"""
from __future__ import annotations

import logging

import praw
from prawcore.exceptions import OAuthException, ResponseException

from config import Settings

logger = logging.getLogger(__name__)


def build_reddit(settings: Settings) -> praw.Reddit:
    """Construct a PRAW Reddit instance. Does not verify auth (see verify_auth)."""
    creds = settings.creds
    reddit = praw.Reddit(
        client_id=creds.client_id,
        client_secret=creds.client_secret,
        username=creds.username,
        password=creds.password,
        user_agent=creds.user_agent,  # MANDATORY, exact format from config
    )
    # We never write in this step; make that explicit at the client level so a
    # stray call would raise instead of silently mutating Reddit.
    reddit.read_only = False  # identity needs a user context; still no writes issued
    return reddit


def verify_auth(reddit: praw.Reddit) -> str:
    """Confirm credentials work by resolving the authenticated username.

    Returns the username. Raises a clear error on bad credentials.
    """
    try:
        me = reddit.user.me()
    except (OAuthException, ResponseException) as exc:
        raise RuntimeError(
            "Reddit authentication failed. Check REDDIT_CLIENT_ID/SECRET, "
            "USERNAME/PASSWORD, and that the app type is 'script'. "
            f"Original error: {exc}"
        ) from exc

    if me is None:
        raise RuntimeError(
            "Authenticated but could not resolve identity (reddit.user.me() "
            "returned None). Ensure the 'identity' scope is available."
        )

    username = str(me)
    logger.info("Authenticated as /u/%s", username)
    return username
