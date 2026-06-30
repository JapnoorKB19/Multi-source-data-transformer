"""Extracts RawCandidate records from an ATS JSON blob.

ATS uses its own field names (org, role, from, to, school, degree_type, major,
contact_email, contact_phone, etc.) - we map them to our canonical intermediate.
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Union
from .base import RawCandidate

logger = logging.getLogger(__name__)

SOURCE = "ats_json"
CONFIDENCE = 0.90


def extract(path: Union[str, Path]) -> List[RawCandidate]:
    results = []
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            data = [data]
        for i, record in enumerate(data):
            try:
                results.append(_parse_record(record, i))
            except Exception as e:
                logger.warning("ATS record %d skipped: %s", i, e)
    except Exception as e:
        logger.error("ATS JSON extractor failed for %s: %s", path, e)
    return results


def _parse_record(rec: Dict, idx: int) -> RawCandidate:
    if not isinstance(rec, dict):
        raise ValueError(f"Expected dict, got {type(rec)}")

    name = rec.get("applicant_name") or None
    email = rec.get("contact_email") or ""
    phone = rec.get("contact_phone") or ""
    city = rec.get("city") or None
    region = rec.get("state") or None
    country = rec.get("country_code") or None
    headline = rec.get("summary") or None

    # Validate email minimally
    emails = [email] if email and "@" in email else []

    # Skills – guard against non-list
    raw_skills = rec.get("skill_tags") or []
    skills = [s for s in raw_skills if isinstance(s, str)] if isinstance(raw_skills, list) else []

    # Work history – ATS uses "org"/"role"/"from"/"to"/"desc"
    experience = []
    work = rec.get("work_history") or []
    if isinstance(work, list):
        for job in work:
            if not isinstance(job, dict):
                continue
            experience.append({
                "company": job.get("org") or None,
                "title": job.get("role") or None,
                "start": job.get("from") or None,
                "end": job.get("to") or None,
                "summary": job.get("desc") or None,
            })

    # Education – ATS uses "school"/"degree_type"/"major"/"grad_year"
    education = []
    edu = rec.get("education_history") or []
    if isinstance(edu, list):
        for item in edu:
            if not isinstance(item, dict):
                continue
            education.append({
                "institution": item.get("school") or None,
                "degree": item.get("degree_type") or None,
                "field": item.get("major") or None,
                "end_year": item.get("grad_year") or None,
            })

    profile_urls = rec.get("profile_urls") or {}
    linkedin = profile_urls.get("linkedin") if isinstance(profile_urls, dict) else None
    github = profile_urls.get("github") if isinstance(profile_urls, dict) else None

    return RawCandidate(
        source_name=SOURCE,
        source_confidence=CONFIDENCE,
        full_name=name,
        emails=emails,
        phones=[phone] if phone else [],
        location_city=city,
        location_region=region,
        location_country=country,
        linkedin_url=linkedin,
        github_url=github,
        headline=headline,
        skills=skills,
        experience=experience,
        education=education,
        raw_extra={"applicant_id": rec.get("applicant_id")},
    )
