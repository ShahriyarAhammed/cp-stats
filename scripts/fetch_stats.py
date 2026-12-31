#!/usr/bin/env python3
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.json"
OUT_PATH = ROOT / "data" / "stats.json"


def fetch_json(url, headers=None):
    req = Request(url, headers=headers or {"User-Agent": "cp-stats-bot/1.0"})
    with urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_text(url, headers=None):
    req = Request(url, headers=headers or {"User-Agent": "cp-stats-bot/1.0"})
    with urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def safe_int(value):
    try:
        return int(value)
    except Exception:
        return None


def fetch_codeforces(handle):
    base = {
        "handle": handle,
        "rating": None,
        "maxRating": None,
        "rank": None,
        "solved": None,
        "url": f"https://codeforces.com/profile/{handle}",
        "error": None,
    }
    if not handle or "your_" in handle:
        base["error"] = "Handle not configured"
        return base
    try:
        info = fetch_json(f"https://codeforces.com/api/user.info?handles={handle}")
        if info.get("status") != "OK" or not info.get("result"):
            base["error"] = "User not found"
            return base
        user = info["result"][0]
        base["rating"] = safe_int(user.get("rating"))
        base["maxRating"] = safe_int(user.get("maxRating"))
        base["rank"] = user.get("rank")
    except Exception as e:
        base["error"] = f"info: {e}"
        return base

    # Count solved problems (distinct problems with OK verdict)
    try:
        status = fetch_json(f"https://codeforces.com/api/user.status?handle={handle}&from=1&count=100000")
        if status.get("status") == "OK":
            solved = set()
            for sub in status.get("result", []):
                if sub.get("verdict") == "OK":
                    prob = sub.get("problem", {})
                    key = (prob.get("contestId"), prob.get("index"))
                    if key[0] is not None and key[1] is not None:
                        solved.add(key)
            base["solved"] = len(solved)
        else:
            base["error"] = "Could not fetch submissions"
    except Exception as e:
        # keep rating info but record solved error
        base["error"] = f"status: {e}"
    return base


def fetch_codechef(handle):
    base = {
        "handle": handle,
        "rating": None,
        "maxRating": None,
        "rank": None,
        "solved": None,
        "url": f"https://www.codechef.com/users/{handle}",
        "error": None,
    }
    if not handle or "your_" in handle:
        base["error"] = "Handle not configured"
        return base
    # Try unofficial public API first
    try:
        data = fetch_json(f"https://codechef-api.vercel.app/handle/{handle}")
        # The API shape can vary; handle common keys defensively.
        if isinstance(data, dict) and data.get("success") is False:
            raise ValueError(data.get("message") or "not found")
        base["rating"] = safe_int(data.get("currentRating") or data.get("rating"))
        base["maxRating"] = safe_int(data.get("highestRating") or data.get("maxRating"))
        base["rank"] = data.get("stars") or data.get("globalRank") or data.get("rank")
        # solved count may be in different places
        solved = data.get("totalSolved")
        if solved is None:
            # some variants return problem lists
            solved = 0
            for k, v in data.items():
                if isinstance(v, list) and "solved" in k.lower():
                    solved += len(v)
            if solved == 0:
                solved = None
        base["solved"] = safe_int(solved)
        if base["rating"] is None and base["solved"] is None:
            base["error"] = "No data parsed (API may have changed)"
    except Exception as e:
        base["error"] = f"api: {e}"

    # Fallback/supplement: scrape profile page for missing fields (esp. solved count)
    if base["solved"] is None or base["rating"] is None:
        try:
            html = fetch_text(base["url"])
            m = re.search(r'"currentRating"\s*:\s*(\d+)', html)
            if m and base["rating"] is None:
                base["rating"] = safe_int(m.group(1))
            m = re.search(r'"highestRating"\s*:\s*(\d+)', html)
            if m and base["maxRating"] is None:
                base["maxRating"] = safe_int(m.group(1))
            m = re.search(r'"globalRank"\s*:\s*(\d+)', html)
            if m and base["rank"] is None:
                base["rank"] = f"Global #{m.group(1)}"
            m = re.search(r'Total Problems Solved:\s*(\d+)', html)
            if m and base["solved"] is None:
                base["solved"] = safe_int(m.group(1))
            # clear error if we have meaningful data
            if base["rating"] is not None or base["solved"] is not None:
                base["error"] = None
        except Exception as e:
            if base["error"]:
                base["error"] = f"{base['error']}; scrape: {e}"
            else:
                base["error"] = f"scrape: {e}"
    return base


def fetch_atcoder(handle):
    base = {
        "handle": handle,
        "rating": None,
        "maxRating": None,
        "rank": None,
        "solved": None,
        "url": f"https://atcoder.jp/users/{handle}",
        "error": None,
    }
    if not handle or "your_" in handle:
        base["error"] = "Handle not configured"
        return base
    # Rating/history from unofficial API
    try:
        history = fetch_json(f"https://atcoder.jp/users/{handle}/history/json")
        if isinstance(history, list) and history:
            rated = [h for h in history if h.get("IsRated")]
            source = rated if rated else history
            last = source[-1]
            rating = safe_int(last.get("NewRating"))
            # If user has never been rated, keep rating as None instead of 0
            if rated:
                base["rating"] = rating
                base["maxRating"] = max((safe_int(h.get("NewRating")) or 0) for h in rated)
            else:
                base["rating"] = None
                base["maxRating"] = None
        elif isinstance(history, list):
            base["rating"] = None
            base["maxRating"] = None
    except Exception as e:
        base["error"] = f"history: {e}"

    # Solved count from kenkoooo (community API)
    try:
        solved_data = fetch_json(f"https://kenkoooo.com/atcoder/atcoder-api/v3/user/ac_rank?user={handle}")
        # ac_rank returns rank info, not count; use accepted_count endpoint instead
    except Exception:
        pass
    try:
        ac = fetch_json(f"https://kenkoooo.com/atcoder/atcoder-api/v3/user/ac_rank?user={handle}")
        # This endpoint returns {"count": ..., "rank": ...}
        if isinstance(ac, dict) and "count" in ac:
            base["solved"] = safe_int(ac.get("count"))
            if ac.get("rank") is not None and base["rank"] is None:
                base["rank"] = f"AC rank #{ac.get('rank')}"
    except Exception:
        # fallback: try another endpoint
        try:
            # older endpoint
            ac2 = fetch_json(f"https://kenkoooo.com/atcoder/atcoder-api/v2/user_info?user={handle}")
            if isinstance(ac2, dict):
                base["solved"] = safe_int(ac2.get("accepted_count"))
        except Exception as e:
            if base["error"]:
                base["error"] += f"; solved: {e}"
            else:
                base["error"] = f"solved: {e}"

    # If history failed but page exists, try scraping rating
    if base["rating"] is None:
        try:
            html = fetch_text(f"https://atcoder.jp/users/{handle}")
            m = re.search(r'Rating</th><td><span[^>]*>(\d+)</span>', html)
            if m:
                base["rating"] = safe_int(m.group(1))
                base["error"] = None
        except Exception:
            pass
    return base


def fetch_cses(user_id):
    base = {
        "handle": user_id,
        "rating": None,
        "maxRating": None,
        "rank": "N/A",
        "solved": None,
        "url": f"https://cses.fi/user/{user_id}",
        "error": None,
    }
    if not user_id or "your_" in str(user_id):
        base["error"] = "User ID not configured (use your numeric CSES user id)"
        return base
    try:
        html = fetch_text(base["url"])
        # CSES profile shows "Solved tasks: N"
        # Also sometimes appears as <td>Task count:</td><td>N</td> etc. Be flexible.
        solved = None
        for pat in [
            r'Solved tasks:\s*</td>\s*<td[^>]*>\s*(\d+)',
            r'Solved tasks:\s*(\d+)',
            r'tasks?\s*solved[^0-9]*(\d+)',
        ]:
            m = re.search(pat, html, re.IGNORECASE)
            if m:
                solved = safe_int(m.group(1))
                break
        if solved is None:
            # count solved icons/links as fallback is unreliable; report parse issue
            base["error"] = "Could not parse solved count (profile may be private or layout changed)"
        else:
            base["solved"] = solved
    except Exception as e:
        base["error"] = str(e)
    return base


def get_handle(cfg_value):
    """Accepts a string handle or an object like {"handle": "...", "solved": 10}."""
    if isinstance(cfg_value, dict):
        handle = cfg_value.get("handle") or cfg_value.get("id") or cfg_value.get("user") or ""
        return str(handle).strip(), cfg_value
    return str(cfg_value or "").strip(), {}


def apply_overrides(profile, overrides):
    """Apply manual override fields from config (e.g. solved/rating/rank)."""
    if not isinstance(overrides, dict):
        return profile
    for key in ("rating", "maxRating", "rank", "solved"):
        if key in overrides and overrides[key] is not None and overrides[key] != "":
            profile[key] = overrides[key]
            # If we manually provided a value, clear a "not configured"/parse error for that field context
    # Allow explicit note
    if overrides.get("note"):
        note = str(overrides["note"])
        profile["error"] = (profile.get("error") + "; " + note) if profile.get("error") else note
    # If all key visible fields are manually set, clear fetch errors
    if any(k in overrides for k in ("rating", "solved")) and profile.get("error"):
        # keep only non-fetch-related notes; simplest: clear when override present
        # but preserve if it's a real config issue
        if "not configured" not in str(profile["error"]).lower():
            profile["error"] = None
    return profile


def main():
    config = json.loads(CONFIG_PATH.read_text())
    profiles = {}

    cf_handle, cf_over = get_handle(config.get("codeforces", ""))
    cc_handle, cc_over = get_handle(config.get("codechef", ""))
    ac_handle, ac_over = get_handle(config.get("atcoder", ""))
    cses_handle, cses_over = get_handle(config.get("cses", ""))

    profiles["codeforces"] = apply_overrides(fetch_codeforces(cf_handle), cf_over)
    profiles["codechef"] = apply_overrides(fetch_codechef(cc_handle), cc_over)
    profiles["atcoder"] = apply_overrides(fetch_atcoder(ac_handle), ac_over)
    profiles["cses"] = apply_overrides(fetch_cses(cses_handle), cses_over)

    out = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "profiles": profiles,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote stats to {OUT_PATH}")
    # Print a small summary
    for k, v in profiles.items():
        print(f"- {k}: rating={v.get('rating')} solved={v.get('solved')} err={v.get('error')}")


if __name__ == "__main__":
    main()
