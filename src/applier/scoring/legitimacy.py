"""Legitimacy gate — ported from career-ops oferta.md Block G.

This is the cost-saving gate: before spending Sonnet tokens on a tailored
resume + cover letter, check if the posting smells like a ghost/scam.
Suspicious tier -> skip doc generation entirely, mark as Discarded.

Two detection layers:
  1. Deterministic heuristics (free, no API) — obvious red flags
  2. LLM tier from the A-G rubric Block G (already computed by AIScorer)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


GHOST_PHRASES = (
    "always hiring",
    "pipeline role",
    "evergreen",
    "ongoing hire",
    "rolling basis",
)

SCAM_PHRASES = (
    "no experience required",
    "work from home immediately",
    "earn $",
    "unlimited earning",
    "bitcoin payment",
    "telegram only",
    "whatsapp only",
)

# Contradiction pattern: entry-level title demanding senior/staff-level years
SENIORITY_CONTRADICTIONS = (
    ("intern", 5),
    ("junior", 7),
    ("entry", 5),
    ("entry-level", 5),
)


@dataclass
class LegitimacyVerdict:
    tier: str                       # high_confidence | proceed_with_caution | suspicious
    signals: list[str]
    should_skip: bool               # True -> don't spend Sonnet tokens


def heuristic_tier(job: dict) -> LegitimacyVerdict:
    """Cheap, deterministic pre-check. Runs before any LLM call."""
    title = (job.get("title") or "").lower()
    desc = (job.get("description") or "").lower()
    signals: list[str] = []
    score = 0   # positive = good, negative = bad

    # Scam phrases — immediate suspicious
    for phrase in SCAM_PHRASES:
        if phrase in desc:
            signals.append(f"scam-phrase: {phrase}")
            score -= 5

    # Ghost phrases — soft signal
    for phrase in GHOST_PHRASES:
        if phrase in desc:
            signals.append(f"ghost-phrase: {phrase}")
            score -= 1

    # Description too short = boilerplate
    if len(desc) < 200:
        signals.append("description-under-200-chars")
        score -= 2
    elif len(desc) > 500:
        score += 1

    # Seniority contradictions (entry + high years)
    import re
    years_match = re.search(r"(\d{1,2})\+?\s*year", desc)
    if years_match:
        years = int(years_match.group(1))
        for entry_term, threshold in SENIORITY_CONTRADICTIONS:
            if entry_term in title and years >= threshold:
                signals.append(f"contradiction: {entry_term} title + {years}yr ask")
                score -= 3

    # Freshness (if we have posted_date)
    posted = job.get("posted_date")
    if isinstance(posted, datetime):
        age_days = (datetime.now(tz=timezone.utc) - posted.replace(tzinfo=timezone.utc)).days
        if age_days <= 7:
            score += 2
        elif age_days > 60:
            signals.append(f"stale-posting: {age_days}d old")
            score -= 1

    # Positive: specific salary band mentioned
    if job.get("salary_min") or "$" in desc or "₹" in desc:
        score += 1

    if score <= -4:
        tier = "suspicious"
    elif score <= 0:
        tier = "proceed_with_caution"
    else:
        tier = "high_confidence"

    return LegitimacyVerdict(
        tier=tier,
        signals=signals,
        should_skip=(tier == "suspicious"),
    )


def combine_tiers(heuristic: str, llm: str) -> str:
    """Take the stricter of heuristic vs LLM tier."""
    order = {"high_confidence": 2, "proceed_with_caution": 1, "suspicious": 0}
    h = order.get(heuristic, 1)
    l = order.get(llm, 1)
    worst = min(h, l)
    for k, v in order.items():
        if v == worst:
            return k
    return "proceed_with_caution"
