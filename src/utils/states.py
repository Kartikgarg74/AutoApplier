"""Canonical application states — ported from career-ops templates/states.yml.

Source of truth for `Application.status` and `Job.application_status`.
Keeps the tracker normalized and enables downstream pattern analysis.
"""

from enum import Enum


class AppState(str, Enum):
    EVALUATED = "Evaluated"    # Report completed, pending decision
    APPLIED = "Applied"        # Application sent
    RESPONDED = "Responded"    # Company responded
    INTERVIEW = "Interview"    # In interview process
    OFFER = "Offer"            # Offer received
    REJECTED = "Rejected"      # Rejected by company
    DISCARDED = "Discarded"    # Discarded by candidate or offer closed
    SKIP = "SKIP"              # Doesn't fit, don't apply


CANONICAL_STATES = {s.value for s in AppState}

_LEGACY_MAP = {
    "scored": AppState.EVALUATED.value,
    "scraped": AppState.EVALUATED.value,
    "applied": AppState.APPLIED.value,
    "submitted": AppState.APPLIED.value,
    "pending": AppState.EVALUATED.value,
    "responded": AppState.RESPONDED.value,
    "interview": AppState.INTERVIEW.value,
    "offer": AppState.OFFER.value,
    "rejected": AppState.REJECTED.value,
    "discarded": AppState.DISCARDED.value,
    "skip": AppState.SKIP.value,
    "skipped": AppState.SKIP.value,
}


def normalize_state(raw: str) -> str:
    """Map a legacy/free-text status to a canonical state.

    Unknown values collapse to EVALUATED so we never break downstream.
    """
    if not raw:
        return AppState.EVALUATED.value
    cleaned = raw.strip().replace("*", "").lower()
    if cleaned in _LEGACY_MAP:
        return _LEGACY_MAP[cleaned]
    for canonical in CANONICAL_STATES:
        if canonical.lower() == cleaned:
            return canonical
    return AppState.EVALUATED.value
