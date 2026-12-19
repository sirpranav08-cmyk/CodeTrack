import asyncio
import re
import time
from typing import Any, Dict, Optional, Tuple

import httpx

from app.core.config import settings

USER_AGENT = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
CODECHEF_PROFILE_URL = "https://www.codechef.com/users/{username}"

_cc_semaphore = asyncio.Semaphore(3)
_cc_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}


def clear_codechef_cache():
    _cc_cache.clear()


def _parse_codechef_html(html: str, username: str) -> Dict[str, Any]:
    # Check if user page actually exists
    if "404" in html[:2000] and "page not found" in html[:5000].lower():
        raise ValueError(f"CodeChef user '{username}' not found.")

    # Current rating: look for div/span with class="rating-number" outside <style>
    stripped = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.S | re.I)
    stripped = re.sub(r"<script[^>]*>.*?</script>", "", stripped, flags=re.S | re.I)

    rating_m = re.search(r'class="rating-number"[^>]*>\s*(\d+)', stripped)
    current_rating = int(rating_m.group(1)) if rating_m else None

    highest_m = re.search(r"\(Highest Rating\s*(\d+)\)", stripped, re.I)
    highest_rating = int(highest_m.group(1)) if highest_m else current_rating

    # Stars: count &#9733; or ★ inside rating-star container
    star_block_m = re.search(r'class="rating-star"[^>]*>(.*?)</div>', stripped, re.S)
    stars: Optional[str] = None
    if star_block_m:
        star_count = len(re.findall(r"(?:&#9733;|★)", star_block_m.group(1)))
        if star_count > 0:
            stars = f"{star_count}★"

    # Global & Country rank
    global_rank_m = re.search(r"class=['\"]global-rank['\"][^>]*>\s*(\d+)\s*<", stripped)
    global_rank = int(global_rank_m.group(1)) if global_rank_m else None

    country_rank_m = re.search(r"class=['\"]country-rank['\"][^>]*>\s*(\d+)\s*<", stripped)
    country_rank = int(country_rank_m.group(1)) if country_rank_m else None

    # Total problems solved
    solved_m = re.search(r"Total Problems Solved:\s*(\d+)", stripped, re.I)
    if solved_m:
        total_solved = int(solved_m.group(1))
    else:
        alt_m = re.search(r"Fully Solved\s*\((\d+)\)", stripped, re.I)
        total_solved = int(alt_m.group(1)) if alt_m else 0

    # Contests participated
    contest_m = re.search(r"Contests\s*\((\d+)\)", stripped, re.I)
    contest_count = int(contest_m.group(1)) if contest_m else 0

    # Validate that the page actually contained recognizable CodeChef profile markers
    has_marker = any([
        rating_m is not None,
        solved_m is not None,
        "fully solved" in stripped.lower(),
        "rating-header" in stripped.lower(),
    ])
    if not has_marker:
        raise ValueError(
            f"Could not validate CodeChef profile HTML for '{username}' (layout may have changed or profile is unavailable)."
        )

    return {
        "current_rating": current_rating,
        "highest_rating": highest_rating,
        "stars": stars,
        "global_rank": global_rank,
        "country_rank": country_rank,
        "total_solved": total_solved,
        "contest_count": contest_count,
    }


async def fetch_codechef_user_stats(username: str, force_refresh: bool = False) -> Dict[str, Any]:
    clean_user = username.strip()
    cache_key = clean_user.lower()
    now = time.monotonic()
    if not force_refresh and cache_key in _cc_cache:
        ts, payload = _cc_cache[cache_key]
        if (now - ts) < settings.cache_ttl_seconds:
            return payload

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Encoding": "gzip, deflate",
    }

    last_exc: Optional[Exception] = None
    async with httpx.AsyncClient(headers=headers, timeout=settings.api_timeout_seconds, follow_redirects=True) as client:
        for attempt in range(3):
            try:
                async with _cc_semaphore:
                    resp = await client.get(CODECHEF_PROFILE_URL.format(username=clean_user))
                if resp.status_code == 404:
                    raise ValueError(f"CodeChef user '{clean_user}' not found.")
                if resp.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(0.8 * (2 ** attempt))
                    continue
                resp.raise_for_status()
                # If redirected back to homepage / login, treat as not found
                if f"/users/" not in str(resp.url).lower():
                    raise ValueError(f"CodeChef user '{clean_user}' not found.")
                payload = _parse_codechef_html(resp.text, clean_user)
                _cc_cache[cache_key] = (time.monotonic(), payload)
                return payload
            except ValueError:
                raise
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                await asyncio.sleep(0.8 * (2 ** attempt))

    if last_exc:
        raise last_exc
    raise RuntimeError(f"CodeChef request failed for '{clean_user}'.")
