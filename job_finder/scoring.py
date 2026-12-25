"""Filtering and scoring. Pure functions over job dicts."""
from __future__ import annotations

import re

from . import config


def _text(job: dict) -> str:
    return f"{job.get('title','')} {job.get('description','')}".lower()


def geo_eligible(job: dict) -> tuple[bool, str]:
    """Return (eligible, reason).

    Deny patterns win over allow patterns — better to drop a real match
    than surface jobs you can't legally take.
    """
    loc = (job.get("location") or "").lower()
    text = _text(job)

    for pat in config.GEO_DENY:
        if pat in loc:
            return False, f"location excludes: '{pat}'"
    # deny patterns in description only when they look like a hard requirement
    for pat in config.GEO_DENY:
        if pat in ("hybrid", "on-site", "onsite", "in-office", "in office"):
            continue  # too noisy in body text
        if pat in text:
            return False, f"description excludes: '{pat}'"
    if not loc:
        return True, "no location restriction found"
    for pat in config.GEO_ALLOW:
        if pat in loc:
            return True, f"allows: '{pat}'"
    # Unknown location like "Berlin office" — keep but flag
    return True, f"unverified location: '{loc[:50]}'"


def score(job: dict) -> int:
    text = _text(job)
    title = (job.get("title") or "").lower()
    total = 0
    for group, keywords in config.ROLE_KEYWORDS.items():
        w = config.WEIGHTS[group]
        for kw in keywords:
            if kw in text:
                total += w
                if kw in title:
                    total += w  # title hits count double
    return total


def excluded(job: dict) -> bool:
    title = (job.get("title") or "").lower()
    return any(pat in title for pat in config.EXCLUDE_TITLE)


def evaluate(job: dict) -> dict | None:
    """Return job with score/reasons attached, or None if rejected."""
    if excluded(job):
        return None
    ok, reason = geo_eligible(job)
    if not ok:
        return None
    s = score(job)
    if s < config.MIN_SCORE:
        return None
    job = dict(job)
    job["score"] = s
    job["geo_reason"] = reason
    return job
