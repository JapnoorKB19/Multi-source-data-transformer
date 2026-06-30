"""Merges multiple RawCandidate records (from different sources) for the same
person into one canonical CanonicalProfile.

Merge policy
------------
* Identity match: group records by normalized email (primary key).
  If a record has no email, try fuzzy name match (normalized lowercase)
  against existing groups before creating a new group.
* Scalar fields (full_name, headline, location, years_experience):
  pick the value from the highest-confidence source that has it.
* List fields (emails, phones, skills, experience, education):
  union across all sources, deduplicated.
* Provenance: every field records which source(s) and method contributed.
* Confidence: per-field = base source confidence, reduced if multiple
  sources conflict. Overall = weighted average of populated required fields.
"""
import hashlib
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Optional, List, Dict, Tuple

from .extractors.base import RawCandidate
from .normalizers.phone import to_e164
from .normalizers.date import to_yyyy_mm
from .normalizers.location import normalize_location
from .normalizers.skills import canonicalize_skills

logger = logging.getLogger(__name__)

# Source priority (higher = more trusted)
_SOURCE_PRIORITY = {
    "ats_json": 4,
    "recruiter_csv": 3,
    "github": 2,
    "recruiter_notes": 1,
}


@dataclass
class CanonicalProfile:
    candidate_id: str
    full_name: Optional[str] = None
    emails: List[str] = field(default_factory=list)
    phones: List[str] = field(default_factory=list)
    location: Dict = field(default_factory=dict)
    links: Dict = field(default_factory=dict)
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[Dict] = field(default_factory=list)
    experience: List[Dict] = field(default_factory=list)
    education: List[Dict] = field(default_factory=list)
    provenance: List[Dict] = field(default_factory=list)
    overall_confidence: float = 0.0


def _norm_email(e: str) -> str:
    return e.strip().lower()


def _norm_name(n: str) -> str:
    return re.sub(r"\s+", " ", n.strip().lower())


def _priority(source: str) -> int:
    return _SOURCE_PRIORITY.get(source, 0)


def _candidate_id(emails: List[str], name: Optional[str]) -> str:
    """Stable ID: SHA1 of sorted emails; fallback to name hash."""
    key = "|".join(sorted(e.lower() for e in emails)) if emails else (name or "unknown").lower()
    return "cand_" + hashlib.sha1(key.encode()).hexdigest()[:12]


def _group_records(records: List[RawCandidate]) -> List[List[RawCandidate]]:
    """Group records belonging to the same person."""
    groups: List[List[RawCandidate]] = []
    email_to_group: Dict[str, int] = {}
    name_to_group: Dict[str, int] = {}

    for rec in records:
        norm_emails = {_norm_email(e) for e in rec.emails if e and "@" in e}
        norm_name = _norm_name(rec.full_name) if rec.full_name else None

        matched_group = None
        for ne in norm_emails:
            if ne in email_to_group:
                matched_group = email_to_group[ne]
                break
        if matched_group is None and norm_name:
            matched_group = name_to_group.get(norm_name)

        if matched_group is None:
            matched_group = len(groups)
            groups.append([])

        groups[matched_group].append(rec)
        for ne in norm_emails:
            email_to_group[ne] = matched_group
        if norm_name and norm_name not in name_to_group:
            name_to_group[norm_name] = matched_group

    return groups


def _add_provenance(provenance: list, field_name: str, source: str, method: str):
    provenance.append({"field": field_name, "source": source, "method": method})


def _pick_scalar(records: List[RawCandidate], attr: str, field_name: str,
                 provenance: list) -> Tuple[Any, float]:
    """Return (value, confidence) from highest-priority source that has the attr."""
    candidates = [(getattr(r, attr), r.source_confidence, r.source_name)
                  for r in records if getattr(r, attr) is not None]
    if not candidates:
        return None, 0.0
    # Sort by source priority desc, then confidence desc
    candidates.sort(key=lambda x: (_priority(x[2]), x[1]), reverse=True)
    val, conf, src = candidates[0]
    method = "direct_field"
    # Detect conflict: other sources have different non-null values
    other_vals = {str(v) for v, _, _ in candidates[1:] if v is not None}
    if other_vals and str(val) not in other_vals:
        conf *= 0.85  # slight penalty for conflict
    _add_provenance(provenance, field_name, src, method)
    return val, conf


def _merge_lists_dedup(items: List[str]) -> List[str]:
    seen = set()
    out = []
    for item in items:
        key = item.lower().strip()
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def merge(records: List[RawCandidate]) -> List[CanonicalProfile]:
    groups = _group_records(records)
    profiles = []
    for group in groups:
        profiles.append(_merge_group(group))
    return profiles


def _merge_group(group: List[RawCandidate]) -> CanonicalProfile:
    prov: List[Dict] = []

    # --- Emails ---
    all_emails_raw = []
    for r in group:
        all_emails_raw.extend(r.emails)
    emails = _merge_lists_dedup(
        [e for e in all_emails_raw if e and "@" in e and "." in e.split("@")[1]]
    )
    if emails:
        _add_provenance(prov, "emails", ",".join({r.source_name for r in group if r.emails}), "union")

    # --- Phones ---
    all_phones_raw = []
    for r in group:
        all_phones_raw.extend(r.phones)
    phones_normalized = []
    seen_phones = set()
    for p in all_phones_raw:
        e164 = to_e164(p)
        if e164 and e164 not in seen_phones:
            seen_phones.add(e164)
            phones_normalized.append(e164)
    if phones_normalized:
        _add_provenance(prov, "phones", ",".join({r.source_name for r in group if r.phones}), "e164_normalization")

    # --- full_name ---
    full_name, name_conf = _pick_scalar(group, "full_name", "full_name", prov)

    # --- Location ---
    loc_city, loc_conf_c = _pick_scalar(group, "location_city", "location.city", prov)
    loc_region, _ = _pick_scalar(group, "location_region", "location.region", prov)
    loc_country, _ = _pick_scalar(group, "location_country", "location.country", prov)
    loc_free, _ = _pick_scalar(group, "location_freeform", "location.freeform", [])

    if loc_city or loc_region or loc_country:
        location = normalize_location(loc_city, loc_region, loc_country)
        _add_provenance(prov, "location", "merged", "normalize_location")
    elif loc_free:
        location = normalize_location(freeform=loc_free)
        _add_provenance(prov, "location", "merged", "freeform_parse")
    else:
        location = {"city": None, "region": None, "country": None}

    # --- Links ---
    linkedin, _ = _pick_scalar(group, "linkedin_url", "links.linkedin", prov)
    github, _ = _pick_scalar(group, "github_url", "links.github", prov)
    portfolio, _ = _pick_scalar(group, "portfolio_url", "links.portfolio", prov)
    links = {
        "linkedin": linkedin,
        "github": github,
        "portfolio": portfolio,
        "other": [],
    }

    # --- Headline ---
    headline, hl_conf = _pick_scalar(group, "headline", "headline", prov)

    # --- Years experience ---
    yoe, yoe_conf = _pick_scalar(group, "years_experience", "years_experience", prov)

    # --- Skills (union, canonicalized) ---
    all_skills_raw = []
    for r in group:
        all_skills_raw.extend(r.skills)
    canon_skills = canonicalize_skills(all_skills_raw)
    skill_source_map: Dict[str, List[str]] = {}
    for r in group:
        for s in canonicalize_skills(r.skills):
            skill_source_map.setdefault(s, []).append(r.source_name)
    skills_out = [
        {
            "name": s,
            "confidence": round(max(_source_conf(src) for src in skill_source_map.get(s, ["unknown"])), 2),
            "sources": skill_source_map.get(s, []),
        }
        for s in canon_skills
    ]
    if skills_out:
        _add_provenance(prov, "skills", "merged", "union_canonical")

    # --- Experience ---
    experience = _merge_experience(group, prov)

    # --- Education ---
    education = _merge_education(group, prov)

    # --- candidate_id ---
    candidate_id = _candidate_id(emails, full_name)

    # --- Overall confidence ---
    field_confs = [c for c in [name_conf, loc_conf_c, hl_conf, yoe_conf] if c > 0]
    if emails:
        field_confs.append(0.95)
    if phones_normalized:
        field_confs.append(0.90)
    overall = round(sum(field_confs) / len(field_confs), 3) if field_confs else 0.5

    return CanonicalProfile(
        candidate_id=candidate_id,
        full_name=full_name,
        emails=emails,
        phones=phones_normalized,
        location=location,
        links=links,
        headline=headline,
        years_experience=yoe,
        skills=skills_out,
        experience=experience,
        education=education,
        provenance=prov,
        overall_confidence=overall,
    )


def _source_conf(source: str) -> float:
    confs = {"ats_json": 0.90, "recruiter_csv": 0.85, "github": 0.80, "recruiter_notes": 0.70}
    return confs.get(source, 0.65)


def _merge_experience(group: List[RawCandidate], prov: list) -> List[Dict]:
    seen: Dict[str, Dict] = {}
    for r in sorted(group, key=lambda x: _priority(x.source_name), reverse=True):
        for job in r.experience:
            key = (
                (job.get("company") or "").lower().strip(),
                (job.get("title") or "").lower().strip(),
            )
            if key not in seen:
                seen[key] = {
                    "company": job.get("company"),
                    "title": job.get("title"),
                    "start": to_yyyy_mm(job.get("start")),
                    "end": to_yyyy_mm(job.get("end")),
                    "summary": job.get("summary"),
                }
    result = list(seen.values())
    if result:
        _add_provenance(prov, "experience", "merged", "dedup_by_company_title")
    return result


def _merge_education(group: List[RawCandidate], prov: list) -> List[Dict]:
    seen: Dict[str, Dict] = {}
    for r in sorted(group, key=lambda x: _priority(x.source_name), reverse=True):
        for item in r.education:
            key = (item.get("institution") or "").lower().strip()
            if key not in seen:
                seen[key] = {
                    "institution": item.get("institution"),
                    "degree": item.get("degree"),
                    "field": item.get("field"),
                    "end_year": item.get("end_year"),
                }
    result = list(seen.values())
    if result:
        _add_provenance(prov, "education", "merged", "dedup_by_institution")
    return result
