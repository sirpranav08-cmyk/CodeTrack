import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.core.config import settings

USER_AGENT = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
ATCODER_SUBMISSIONS_URL = "https://kenkoooo.com/atcoder/atcoder-api/v3/user/submissions"
ATCODER_PROBLEM_MODELS_URL = "https://kenkoooo.com/atcoder/resources/problem-models.json"
ATCODER_HISTORY_URL = "https://atcoder.jp/users/{username}/history/json"

_problem_models_cache: Tuple[float, Dict[str, Any]] = (0.0, {})
_problem_models_lock = asyncio.Lock()
_user_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_atcoder_semaphore = asyncio.Semaphore(3)


def clear_atcoder_cache():
    global _problem_models_cache, _user_cache
    _problem_models_cache = (0.0, {})
    _user_cache.clear()


async def _request_with_retry(
    client: httpx.AsyncClient,
    url: str,
    params: Optional[Dict[str, Any]] = None,
    max_retries: int = 3,
    allow_404: bool = False,
) -> Optional[httpx.Response]:
    last_exc: Optional[Exception] = None
    for attempt in range(max_retries):
        try:
            async with _atcoder_semaphore:
                resp = await client.get(url, params=params)
            if resp.status_code == 404 and allow_404:
                return resp
            if resp.status_code in (429, 500, 502, 503, 504):
                await asyncio.sleep(0.8 * (2 ** attempt))
                continue
            resp.raise_for_status()
            return resp
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            await asyncio.sleep(0.8 * (2 ** attempt))
    if last_exc:
        raise last_exc
    raise RuntimeError(f"AtCoder API request failed for {url}")


async def get_problem_models(client: httpx.AsyncClient) -> Dict[str, Any]:
    global _problem_models_cache
    now = time.monotonic()
    cached_at, cached_data = _problem_models_cache
    if cached_data and (now - cached_at) < settings.problem_models_ttl_seconds:
        return cached_data

    async with _problem_models_lock:
        now = time.monotonic()
        cached_at, cached_data = _problem_models_cache
        if cached_data and (now - cached_at) < settings.problem_models_ttl_seconds:
            return cached_data
        try:
            resp = await _request_with_retry(client, ATCODER_PROBLEM_MODELS_URL)
            if resp is not None:
                data = resp.json()
                if isinstance(data, dict):
                    _problem_models_cache = (now, data)
                    return data
        except Exception:
            if cached_data:
                return cached_data
    return {}


def classify_atcoder_difficulty(problem_id: str, problem_models: Dict[str, Any]) -> Optional[str]:
    model = problem_models.get(problem_id)
    if isinstance(model, dict) and model.get("difficulty") is not None:
        diff = model["difficulty"]
        if diff < 200:
            return "A"
        if diff < 600:
            return "B"
        if diff < 1000:
            return "C"
        if diff < 1400:
            return "D"
        return "E"

    # Only fall back to letter suffix for ABC contests when model rating is absent
    lower_id = problem_id.lower()
    if lower_id.startswith("abc") and "_" in lower_id:
        suffix = lower_id.rsplit("_", 1)[-1].upper()
        if suffix in ("A", "B", "C", "D", "E"):
            return suffix
    return None


async def fetch_atcoder_user_stats(username: str, force_refresh: bool = False) -> Dict[str, Any]:
    cache_key = username.strip().lower()
    now = time.monotonic()
    if not force_refresh and cache_key in _user_cache:
        ts, payload = _user_cache[cache_key]
        if (now - ts) < settings.cache_ttl_seconds:
            return payload

    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Encoding": "gzip, deflate",
    }

    async with httpx.AsyncClient(headers=headers, timeout=settings.api_timeout_seconds) as client:
        models_task = asyncio.create_task(get_problem_models(client))
        history_task = asyncio.create_task(
            _request_with_retry(
                client,
                ATCODER_HISTORY_URL.format(username=username),
                allow_404=True,
            )
        )

        # Paginate AtCoder Problems submissions (max 500 per request)
        all_submissions: List[Dict[str, Any]] = []
        seen_ids = set()
        from_second = 0
        for _ in range(40):  # safety cap up to 20,000 submissions
            resp = await _request_with_retry(
                client,
                ATCODER_SUBMISSIONS_URL,
                params={"user": username, "from_second": from_second},
            )
            batch = resp.json() if resp is not None else []
            if not isinstance(batch, list) or not batch:
                break

            new_items = 0
            max_epoch = from_second
            for sub in batch:
                sub_id = sub.get("id")
                if sub_id not in seen_ids:
                    seen_ids.add(sub_id)
                    all_submissions.append(sub)
                    new_items += 1
                ep = sub.get("epoch_second", 0)
                if ep > max_epoch:
                    max_epoch = ep

            if len(batch) < 500 or new_items == 0:
                break
            # Re-query from max_epoch (not max_epoch + 1) because seen_ids deduplicates,
            # avoiding dropped submissions when a page splits across the same second.
            from_second = max_epoch
            await asyncio.sleep(0.25)

        problem_models = await models_task
        history_resp = await history_task

        history_not_found = history_resp is not None and history_resp.status_code == 404
        if history_not_found and not all_submissions:
            raise ValueError(f"AtCoder user '{username}' not found.")

        contest_history: List[Dict[str, Any]] = []
        current_rating: Optional[int] = None
        highest_rating: Optional[int] = None
        contest_count = 0

        if history_resp is not None and history_resp.status_code == 200:
            raw_hist = history_resp.json()
            if isinstance(raw_hist, list):
                contest_count = len(raw_hist)
                rated_ratings: List[int] = []
                for item in raw_hist:
                    is_rated = bool(item.get("IsRated", False))
                    old_r = int(item.get("OldRating", 0) or 0)
                    new_r = int(item.get("NewRating", 0) or 0)
                    if is_rated:
                        rated_ratings.append(new_r)
                        current_rating = new_r
                    end_time_str = item.get("EndTime") or item.get("StartTime")
                    try:
                        c_date = datetime.fromisoformat(end_time_str) if end_time_str else datetime.now(timezone.utc)
                        if c_date.tzinfo is None:
                            c_date = c_date.replace(tzinfo=timezone.utc)
                    except ValueError:
                        c_date = datetime.now(timezone.utc)
                    contest_history.append(
                        {
                            "platform": "atcoder",
                            "contest_name": item.get("ContestNameEn") or item.get("ContestName") or "AtCoder Contest",
                            "old_rating": old_r,
                            "new_rating": new_r,
                            "rating_change": new_r - old_r,
                            "contest_date": c_date.astimezone(timezone.utc).isoformat(),
                        }
                    )
                if rated_ratings:
                    highest_rating = max(rated_ratings)

        # Unique AC problems
        unique_ac: Dict[str, Dict[str, Any]] = {}
        for sub in all_submissions:
            if sub.get("result") == "AC":
                pid = sub.get("problem_id")
                if pid and pid not in unique_ac:
                    unique_ac[pid] = sub

        diff_counts = {"A": 0, "B": 0, "C": 0, "D": 0, "E": 0}
        for pid in unique_ac:
            cat = classify_atcoder_difficulty(pid, problem_models)
            if cat in diff_counts:
                diff_counts[cat] += 1

        sorted_recent = sorted(
            all_submissions,
            key=lambda s: s.get("epoch_second", 0),
            reverse=True,
        )[:10]
        recent_submissions = [
            {
                "id": s.get("id"),
                "problem_id": s.get("problem_id"),
                "contest_id": s.get("contest_id"),
                "result": s.get("result"),
                "language": s.get("language"),
                "epoch_second": s.get("epoch_second"),
            }
            for s in sorted_recent
        ]

        payload = {
            "current_rating": current_rating,
            "highest_rating": highest_rating,
            "total_solved": len(unique_ac),
            "contest_count": contest_count,
            "difficulty_statistics": diff_counts,
            "recent_submissions": recent_submissions,
            "contest_history": contest_history,
        }
        _user_cache[cache_key] = (time.monotonic(), payload)
        return payload
