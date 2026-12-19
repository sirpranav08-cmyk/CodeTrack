import asyncio
import time
from typing import Any, Dict, Optional, Tuple

import httpx

from app.core.config import settings

USER_AGENT = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql"

LEETCODE_QUERY = """
query getUserProfile($username: String!) {
  matchedUser(username: $username) {
    username
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
      }
    }
    profile {
      ranking
    }
  }
  userContestRanking(username: $username) {
    rating
    attendedContestsCount
    globalRanking
  }
}
"""

_lc_semaphore = asyncio.Semaphore(3)
_lc_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def clear_leetcode_cache():
    _lc_cache.clear()


async def fetch_leetcode_user_stats(username: str, force_refresh: bool = False) -> Dict[str, Any]:
    clean_user = username.strip()
    cache_key = clean_user.lower()
    now = time.monotonic()
    if not force_refresh and cache_key in _lc_cache:
        ts, payload = _lc_cache[cache_key]
        if (now - ts) < settings.cache_ttl_seconds:
            return payload

    headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": "application/json",
        "Referer": "https://leetcode.com",
    }

    last_exc: Optional[Exception] = None
    async with httpx.AsyncClient(headers=headers, timeout=settings.api_timeout_seconds) as client:
        for attempt in range(3):
            try:
                async with _lc_semaphore:
                    resp = await client.post(
                        LEETCODE_GRAPHQL_URL,
                        json={"query": LEETCODE_QUERY, "variables": {"username": clean_user}},
                    )
                if resp.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(0.8 * (2 ** attempt))
                    continue
                resp.raise_for_status()
                body = resp.json()
                if not isinstance(body, dict):
                    raise RuntimeError("LeetCode API returned an unexpected response format.")
                data = body.get("data") or {}
                matched = data.get("matchedUser")
                if not matched:
                    gql_errors = body.get("errors")
                    if gql_errors:
                        msg = gql_errors[0].get("message") if isinstance(gql_errors[0], dict) else str(gql_errors[0])
                        raise RuntimeError(f"LeetCode GraphQL error for '{clean_user}': {msg}")
                    raise ValueError(f"LeetCode user '{clean_user}' not found.")

                ac_list = (matched.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []
                counts = {"All": 0, "Easy": 0, "Medium": 0, "Hard": 0}
                for item in ac_list:
                    diff = item.get("difficulty")
                    if diff in counts:
                        counts[diff] = int(item.get("count", 0) or 0)

                contest_info = data.get("userContestRanking") or {}
                raw_rating = contest_info.get("rating")
                current_rating = int(round(raw_rating)) if raw_rating is not None else None
                attended_contests = int(contest_info.get("attendedContestsCount", 0) or 0)
                profile_ranking = (matched.get("profile") or {}).get("ranking")
                global_ranking = int(profile_ranking) if profile_ranking is not None else None

                payload = {
                    "current_rating": current_rating,
                    "global_ranking": global_ranking,
                    "attended_contests": attended_contests,
                    "total_solved": counts["All"],
                    "easy_solved": counts["Easy"],
                    "medium_solved": counts["Medium"],
                    "hard_solved": counts["Hard"],
                }
                _lc_cache[cache_key] = (time.monotonic(), payload)
                return payload
            except ValueError:
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                await asyncio.sleep(0.8 * (2 ** attempt))

    if last_exc:
        raise last_exc
    raise RuntimeError(f"LeetCode request failed for '{clean_user}'.")
