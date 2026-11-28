"""Markdown report writer — emits `reports/{###}-{slug}-{YYYY-MM-DD}.md`.

Ported from career-ops `reports/` convention. Every evaluation produces a
human-readable markdown audit trail alongside the SQLite row. The markdown
form is git-diffable and survives schema migrations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


_SLUG_PATTERN = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    value = (value or "unknown").lower()
    value = _SLUG_PATTERN.sub("-", value).strip("-")
    return value or "unknown"


@dataclass
class ReportMeta:
    number: int
    slug: str
    date: str   # YYYY-MM-DD
    path: Path


class MarkdownReportWriter:
    """Writes one markdown report per evaluated job."""

    def __init__(self, reports_dir: str | Path = "data/reports"):
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def next_number(self) -> int:
        """Next sequential 3-digit number based on existing files."""
        existing = list(self.reports_dir.glob("*.md"))
        if not existing:
            return 1
        nums = []
        for p in existing:
            m = re.match(r"^(\d{3})-", p.name)
            if m:
                nums.append(int(m.group(1)))
        return (max(nums) + 1) if nums else 1

    def write(self, job: dict, scoring: Any, legitimacy_tier: str = "proceed_with_caution") -> ReportMeta:
        """Write a single report to disk. Returns its metadata.

        `scoring` is a ScoringResult (duck-typed on attributes used below).
        """
        num = self.next_number()
        company_slug = slugify(job.get("company", "unknown"))
        date_str = datetime.utcnow().strftime("%Y-%m-%d")
        filename = f"{num:03d}-{company_slug}-{date_str}.md"
        path = self.reports_dir / filename

        blocks = getattr(scoring, "blocks", None) or {}
        score = getattr(scoring, "relevance_score", 0) or 0
        score_5 = round(score / 20, 1) if score else 0.0

        md = self._render(
            job=job,
            scoring=scoring,
            blocks=blocks,
            legitimacy_tier=legitimacy_tier,
            score_5=score_5,
            date_str=date_str,
            num=num,
        )
        path.write_text(md, encoding="utf-8")

        return ReportMeta(number=num, slug=company_slug, date=date_str, path=path)

    # ---- rendering -------------------------------------------------------

    def _render(self, job, scoring, blocks, legitimacy_tier, score_5, date_str, num) -> str:
        company = job.get("company", "Unknown")
        title = job.get("title", "Unknown")
        url = job.get("url", "")
        reasoning = getattr(scoring, "reasoning", "") or ""
        recommendation = getattr(scoring, "recommendation", "Skip") or "Skip"
        matching = getattr(scoring, "matching_skills", []) or []
        missing = getattr(scoring, "missing_skills", []) or []
        focus = getattr(scoring, "resume_focus_areas", []) or []
        hook = getattr(scoring, "cover_letter_hook", "") or ""

        b_a = blocks.get("A_role_summary", {}) if isinstance(blocks, dict) else {}
        b_b = blocks.get("B_cv_match", {}) if isinstance(blocks, dict) else {}
        b_c = blocks.get("C_level_strategy", {}) if isinstance(blocks, dict) else {}
        b_d = blocks.get("D_comp_demand", {}) if isinstance(blocks, dict) else {}
        b_e = blocks.get("E_personalization", {}) if isinstance(blocks, dict) else {}
        b_f = blocks.get("F_interview_plan", {}) if isinstance(blocks, dict) else {}
        b_g = blocks.get("G_legitimacy", {}) if isinstance(blocks, dict) else {}

        lines = [
            f"# Evaluation: {company} — {title}",
            "",
            f"**Number:** {num:03d}",
            f"**Date:** {date_str}",
            f"**Score:** {score_5}/5 ({int(getattr(scoring, 'relevance_score', 0) or 0)}/100)",
            f"**Recommendation:** {recommendation}",
            f"**Legitimacy:** {legitimacy_tier}",
            f"**URL:** {url}",
            "",
            "---",
            "",
            "## A) Role Summary",
            f"- Archetype: {b_a.get('archetype', 'unknown')}",
            f"- Seniority: {b_a.get('seniority', 'unknown')}",
            f"- Work mode: {b_a.get('work_mode', 'unknown')}",
            f"- TL;DR: {b_a.get('tldr', reasoning)}",
            "",
            "## B) CV Match",
            f"- Score: {b_b.get('score', '-')}/100",
            f"- Matching skills: {', '.join(matching) if matching else '-'}",
            f"- Missing skills: {', '.join(missing) if missing else '-'}",
            f"- Hard blockers: {', '.join(b_b.get('hard_blockers', [])) or 'none'}",
            "",
            "## C) Level & Strategy",
            f"- Detected level: {b_c.get('detected_level', 'unknown')}",
            f"- Position as: {b_c.get('position_as', '-')}",
            "",
            "## D) Comp & Demand",
            f"- Salary mentioned: {b_d.get('salary_mentioned', 'unknown')}",
            f"- Demand signal: {b_d.get('demand_signal', 'unknown')}",
            "",
            "## E) Personalization Plan",
            f"- Resume focus areas: {', '.join(focus) if focus else '-'}",
            f"- ATS keywords: {', '.join(b_e.get('top_keywords_for_ats', [])) or '-'}",
            "",
            "## F) Interview Plan",
            f"- Cover letter hook: {hook}",
            f"- STAR+R seeds: {', '.join(b_f.get('star_story_seeds', [])) or '-'}",
            "",
            "## G) Posting Legitimacy",
            f"- Tier: {legitimacy_tier}",
            f"- Positive signals: {', '.join(b_g.get('positive_signals', [])) or '-'}",
            f"- Concerning signals: {', '.join(b_g.get('concerning_signals', [])) or '-'}",
            f"- Notes: {b_g.get('notes', '')}",
            "",
            "---",
            "",
            "## Reasoning",
            reasoning or "(none)",
            "",
        ]
        return "\n".join(lines)
