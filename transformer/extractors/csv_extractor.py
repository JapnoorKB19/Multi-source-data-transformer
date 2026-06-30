"""Extracts RawCandidate records from a recruiter CSV export."""
import csv
import logging
from pathlib import Path
from typing import List, Dict, Union
from .base import RawCandidate

logger = logging.getLogger(__name__)

SOURCE = "recruiter_csv"
CONFIDENCE = 0.85

_FIELD_MAP = {
    "name": "full_name",
    "full_name": "full_name",
    "email": "emails",
    "emails": "emails",
    "phone": "phones",
    "phones": "phones",
    "current_company": "company",
    "title": "title",
    "location": "location_freeform",
    "linkedin_url": "linkedin_url",
    "github_url": "github_url",
    "years_experience": "years_experience",
}


def extract(path: Union[str, Path]) -> List[RawCandidate]:
    results = []
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                try:
                    results.append(_parse_row(row, i))
                except Exception as e:
                    logger.warning("CSV row %d skipped: %s", i, e)
    except Exception as e:
        logger.error("CSV extractor failed for %s: %s", path, e)
    return results


def _parse_row(row: Dict, idx: int) -> RawCandidate:
    # Normalize header casing
    row = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items()}

    name = row.get("name") or row.get("full_name") or ""
    email = row.get("email") or row.get("emails") or ""
    phone = row.get("phone") or row.get("phones") or ""
    company = row.get("current_company") or row.get("company") or ""
    title = row.get("title") or ""
    location = row.get("location") or ""
    linkedin = row.get("linkedin_url") or ""
    github = row.get("github_url") or ""
    yoe_raw = row.get("years_experience") or ""

    years = None
    try:
        years = float(yoe_raw) if yoe_raw else None
    except ValueError:
        pass

    headline = f"{title} at {company}" if title and company else (title or company or None)

    experience = []
    if company or title:
        experience.append({
            "company": company or None,
            "title": title or None,
            "start": None,
            "end": None,
            "summary": None,
        })

    return RawCandidate(
        source_name=SOURCE,
        source_confidence=CONFIDENCE,
        full_name=name or None,
        emails=[email] if email else [],
        phones=[phone] if phone else [],
        location_freeform=location or None,
        linkedin_url=linkedin or None,
        github_url=github or None,
        headline=headline,
        years_experience=years,
        experience=experience,
    )
