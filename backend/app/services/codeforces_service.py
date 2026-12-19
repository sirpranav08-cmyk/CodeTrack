import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import settings

USER_AGENT = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
CF_USER_INFO_URL = "https://codeforces.com/api/user.info"
CF_USER_RATING_URL = "https://codeforces.com/api/user.rating"
CF_USER_STATUS_URL = "https://codeforces.com/api/user.status"

CF_DIFFICULTY_BUCKETS = ["900", "1000", "1100", "1200", "1300", "1400", "1500", "1600"]

_cf_rate_lock = asyncio.Lock()
_last_cf_call = 0.0
_cf_user_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def clear_codeforces_cache():
    _cf_user_cache.clear()


async def _cf_get_with_retry(
    client: httpx.AsyncClient,
    url: str,
    params: Dict[str, Any],
    max_retries: int = 3,
) -> Dict[str, Any]:
    global _last_cf_call
    last_exc: Optional[Exception] = None

    for attempt in range(max_retries):
        try:
            async with _cf_rate_lock:
                elapsed = time.monotonic() - _last_cf_call
                if elapsed < 0.35:
                    await asyncio.sleep(0.35 - elapsed)
                resp = await client.get(url, params=params)
                _last_cf_call = time.monotonic()

            if resp.status_code in (429, 500, 502, 503, 504):
                await asyncio.sleep(1.0 * (2 ** attempt))
                continue

            try:
                data = resp.json()
            except ValueError as exc:
                if resp.status_code >= 500:
                    last_exc = exc
                    await asyncio.sleep(1.0 * (2 ** attempt))
                    continue
                resp.raise_for_status()
                raise RuntimeError("Codeforces API returned a non-JSON response.") from exc

            if not isinstance(data, dict):
                raise RuntimeError("Codeforces API returned an unexpected response format.")

            if resp.status_code == 400 and data.get("status") == "FAILED":
                comment = data.get("comment", "Codeforces user not found.")
                raise ValueError(comment)

            resp.raise_for_status()
            if data.get("status") != "OK":
                raise ValueError(data.get("comment", "Codeforces API returned non-OK status."))
            return data
        except ValueError:
            raise
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            await asyncio.sleep(1.0 * (2 ** attempt))

    if last_exc:
        raise last_exc
    raise RuntimeError(f"Codeforces API request failed for {url}")


async def fetch_codeforces_user_stats(username: str, force_refresh: bool = False) -> Dict[str, Any]:
    cache_key = username.strip().lower()
    now = time.monotonic()
    if not force_refresh and cache_key in _cf_user_cache:
        ts, payload = _cf_user_cache[cache_key]
        if (now - ts) < settings.cache_ttl_seconds:
            return payload

    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Encoding": "gzip, deflate",
    }

    async with httpx.AsyncClient(headers=headers, timeout=settings.api_timeout_seconds) as client:
        info_data = await _cf_get_with_retry(client, CF_USER_INFO_URL, {"handles": username})
        users = info_data.get("result", [])
        if not users:
            raise ValueError(f"Codeforces user '{username}' not found.")
        user_info = users[0]

        current_rating = user_info.get("rating")
        maximum_rating = user_info.get("maxRating")
        current_rank = user_info.get("rank") or "Unrated"
        maximum_rank = user_info.get("maxRank") or "Unrated"

        rating_data = await _cf_get_with_retry(client, CF_USER_RATING_URL, {"handle": username})
        raw_ratings = rating_data.get("result", [])
        contest_history: List[Dict[str, Any]] = []
        for item in raw_ratings:
            old_r = int(item.get("oldRating", 0) or 0)
            new_r = int(item.get("newRating", 0) or 0)
            ts_sec = item.get("ratingUpdateTimeSeconds", 0)
            c_date = datetime.fromtimestamp(ts_sec, tz=timezone.utc) if ts_sec else datetime.now(timezone.utc)
            contest_history.append(
                {
                    "platform": "codeforces",
                    "contest_name": item.get("contestName", "Codeforces Contest"),
                    "old_rating": old_r,
                    "new_rating": new_r,
                    "rating_change": new_r - old_r,
                    "contest_date": c_date.isoformat(),
                }
            )

        submissions: List[Dict[str, Any]] = []
        from_idx = 1
        page_size = 10000
        max_submissions = 50000
        while len(submissions) < max_submissions:
            status_data = await _cf_get_with_retry(
                client,
                CF_USER_STATUS_URL,
                {"handle": username, "from": from_idx, "count": page_size},
            )
            batch = status_data.get("result", [])
            if not batch:
                break
            submissions.extend(batch)
            if len(batch) < page_size:
                break
            from_idx += len(batch)

        unique_solved: Dict[str, Dict[str, Any]] = {}
        for sub in submissions:
            if sub.get("verdict") == "OK":
                prob = sub.get("problem", {})
                cid = prob.get("contestId")
                idx = prob.get("index")
                pname = prob.get("name")
                key = f"{cid}_{idx}" if cid is not None and idx is not None else str(pname)
                if key not in unique_solved:
                    unique_solved[key] = prob

        diff_counts = {bucket: 0 for bucket in CF_DIFFICULTY_BUCKETS}
        for prob in unique_solved.values():
            p_rating = prob.get("rating")
            if p_rating is not None and str(p_rating) in diff_counts:
                diff_counts[str(p_rating)] += 1

        recent_submissions = [
            {
                "id": s.get("id"),
                "problem_name": s.get("problem", {}).get("name"),
                "contest_id": s.get("problem", {}).get("contestId"),
                "index": s.get("problem", {}).get("index"),
                "rating": s.get("problem", {}).get("rating"),
                "verdict": s.get("verdict"),
                "language": s.get("programmingLanguage"),
                "creation_time_seconds": s.get("creationTimeSeconds"),
            }
            for s in submissions[:10]
        ]

        payload = {
            "current_rating": current_rating,
            "maximum_rating": maximum_rating,
            "current_rank": current_rank,
            "maximum_rank": maximum_rank,
            "total_solved": len(unique_solved),
            "contest_count": len(contest_history),
            "difficulty_statistics": diff_counts,
            "recent_submissions": recent_submissions,
            "contest_history": contest_history,
        }
        _cf_user_cache[cache_key] = (time.monotonic(), payload)
        return payload
