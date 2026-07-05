# reddit-commenter

Auto-engagement agent for a single subreddit (default **r/sweden**).

**Current step = scaffold + auth + discovery only.**
It authenticates against the official Reddit API (OAuth2 via PRAW), polls the
target subreddit, filters posts by theme, and **prints + logs** the matches.
It does **not** generate or post comments. `DRY_RUN` is `True` and there is no
write code anywhere in the project yet.

---

## 1. Register a Reddit app

1. Go to <https://www.reddit.com/prefs/apps> (logged in as the account the bot
   will run as).
2. Click **"create another app..."** at the bottom.
3. Fill in:
   - **name**: `reddit-commenter` (anything)
   - **type**: select **`script`** ← important (personal-use, acts as you)
   - **redirect uri**: `http://localhost:8080` (required field, unused for
     script apps)
4. Click **create app**. You'll now see:
   - the short string just under **"personal use script"** → this is your
     **client id**
   - the **secret** field → your **client secret**

### OAuth scopes
This step needs only **`read`** (fetch posts) and **`identity`** (confirm who
we're authenticated as). A `script` app runs as your own user, so these are
available without extra consent. We intentionally do **not** use `submit` /
`edit` / `history` — asking for write access before there's any write code is
an over-scoping red flag.

## 2. Configure environment

```bash
cp .env.example .env
```

Fill in `.env`:

| Variable | Where it comes from |
|---|---|
| `REDDIT_CLIENT_ID` | string under "personal use script" |
| `REDDIT_CLIENT_SECRET` | the "secret" field |
| `REDDIT_USERNAME` | your Reddit username |
| `REDDIT_PASSWORD` | your Reddit password |
| `REDDIT_USER_AGENT` | **must** follow the exact format below |

**User-Agent format (mandatory):**
```
<platform>:<app-id>:<version> (by /u/<username>)
```
e.g. `python:reddit-commenter:0.1.0 (by /u/yourname)`
Reddit rate-limits hard without a proper, unique User-Agent.

Optional overrides (defaults in `config.py`):

| Variable | Default | Meaning |
|---|---|---|
| `REDDIT_SUBREDDIT` | `sweden` | target subreddit |
| `FETCH_LIMIT` | `25` | newest posts scanned per cycle |
| `POLL_MIN_SECONDS` | `60` | min delay between polls |
| `POLL_MAX_SECONDS` | `180` | max delay between polls |
| `DRY_RUN` | `true` | never write to Reddit |

## 3. Install & run

```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# Windows cmd/git-bash: source .venv/Scripts/activate
pip install -r requirements.txt

python main.py
```

You'll see it authenticate as `/u/yourname`, then log a MATCH line for each
new on-theme post. Matches are also appended to `logs/discovery.jsonl`.
Stop with `Ctrl+C`.

---

## How it's wired (so it can grow)

| File | Role |
|---|---|
| `config.py` | all settings + env loading (subreddit, keywords, poll range, `DRY_RUN`) |
| `reddit_client.py` | builds & verifies the authenticated PRAW client |
| `rate_limiter.py` | `HumanJitter` — randomized human-like poll spacing (reusable) |
| `discovery.py` | polling + **`match_theme()`** filter + dedup (`SeenStore`) |
| `main.py` | the loop: auth → poll → filter → report |

**The theme filter is isolated in `discovery.match_theme()`** — right now it's
case-insensitive keyword matching over title + selftext, biased toward
help-seeking and venting posts. Swap that one function for an LLM/classifier
later and nothing else changes.

**Dedup:** processed post ids are persisted to `seen_ids.json`, so restarts
never re-report the same post.

## Not built yet (on purpose)
- No comment generation, no LLM, no posting.
- The only Reddit access issued is read + identity.
