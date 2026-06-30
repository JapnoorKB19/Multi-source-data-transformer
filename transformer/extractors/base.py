"""Intermediate (pre-merge) candidate record produced by each extractor."""
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


@dataclass
class RawCandidate:
    """Flat intermediate record from a single source. All fields optional."""
    source_name: str        # e.g. "csv", "ats_json", "github", "notes"
    source_confidence: float  # base confidence weight for this source

    full_name: Optional[str] = None
    emails: List[str] = field(default_factory=list)
    phones: List[str] = field(default_factory=list)
    location_city: Optional[str] = None
    location_region: Optional[str] = None
    location_country: Optional[str] = None
    location_freeform: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[str] = field(default_factory=list)
    experience: List[Dict] = field(default_factory=list)
    education: List[Dict] = field(default_factory=list)
    raw_extra: Dict = field(default_factory=dict)
