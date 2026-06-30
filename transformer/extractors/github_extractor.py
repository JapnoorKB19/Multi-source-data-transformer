"""Extracts RawCandidate from a GitHub username via the public REST API.

Fetches: /users/{login} for name/bio/location, /users/{login}/repos for
language stats. No auth required for public data; unauthenticated rate limit
is 60 req/hour — sufficient for small pipelines.
"""
import logging
import time
import urllib.request
import json
from typing import Optional, List, Dict, Union
from .base import RawCandidate

logger = logging.getLogger(__name__)

SOURCE = "github"
CONFIDENCE = 0.80
_API_BASE = "https://api.github.com"
_HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "candidate-transformer/1.0"}


def _get(url: str) -> Optional[Union[Dict, List]]:
    try:
        req = urllib.request.Request(url, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        logger.warning("GitHub API request failed for %s: %s", url, e)
        return None


def extract_by_username(username: str) -> Optional[RawCandidate]:
    """Fetch a single GitHub profile by username."""
    username = username.strip().lstrip("@")
    if not username:
        return None

    profile = _get(f"{_API_BASE}/users/{username}")
    if not profile or not isinstance(profile, dict):
        return None

    # Language stats from top repos (up to 30)
    repos = _get(f"{_API_BASE}/users/{username}/repos?per_page=30&sort=pushed") or []
    lang_counts: Dict[str, int] = {}
    if isinstance(repos, list):
        for repo in repos:
            lang = repo.get("language")
            if lang:
                lang_counts[lang] = lang_counts.get(lang, 0) + 1

    skills = list(lang_counts.keys())  # ordered by most-used

    name = profile.get("name") or None
    bio = profile.get("bio") or None
    location = profile.get("location") or None
    blog = profile.get("blog") or None
    html_url = profile.get("html_url") or f"https://github.com/{username}"
    email_raw = profile.get("email") or ""

    return RawCandidate(
        source_name=SOURCE,
        source_confidence=CONFIDENCE,
        full_name=name,
        emails=[email_raw] if email_raw and "@" in email_raw else [],
        location_freeform=location,
        github_url=html_url,
        portfolio_url=blog if blog and blog.startswith("http") else None,
        headline=bio,
        skills=skills,
        raw_extra={"github_login": username, "public_repos": profile.get("public_repos")},
    )


def extract_from_file(path: str) -> List[RawCandidate]:
    """Read usernames (one per line) from a file and fetch each."""
    results = []
    try:
        with open(path, encoding="utf-8") as f:
            usernames = [line.strip() for line in f if line.strip()]
        for uname in usernames:
            candidate = extract_by_username(uname)
            if candidate:
                results.append(candidate)
            time.sleep(0.5)  # gentle rate limiting
    except Exception as e:
        logger.error("GitHub extractor failed for %s: %s", path, e)
    return results
