"""Extracts RawCandidate records from free-text recruiter notes (.txt).

Strategy:
  1. Split file into per-candidate blocks using "--- Name (email) ---" headers.
  2. Within each block, use regex patterns to find phones, URLs, skills, and
     education mentions.
  3. Years-of-experience extracted from phrases like "N years experience/total".
  4. Skills extracted against a known vocabulary to avoid hallucination.

This is deliberately conservative: we only extract what we can pattern-match;
anything ambiguous stays null.
"""
import re
import logging
from typing import Optional, List
from .base import RawCandidate

logger = logging.getLogger(__name__)

SOURCE = "recruiter_notes"
CONFIDENCE = 0.70

# Known skill keywords — conservative list to avoid false positives
_SKILL_KEYWORDS = {
    "python", "go", "golang", "javascript", "typescript", "node.js", "nodejs",
    "react", "reactjs", "kubernetes", "k8s", "aws", "gcp", "azure", "sql",
    "postgresql", "mysql", "tensorflow", "pytorch", "machine learning", "ml",
    "deep learning", "nlp", "spark", "apache spark", "docker", "rest", "rest apis",
    "distributed systems", "microservices", "data pipelines",
    "java", "scala", "rust", "c++", "c#", "ruby", "php", "swift", "kotlin",
    "redis", "mongodb", "elasticsearch", "kafka", "rabbitmq",
    "git", "ci/cd", "devops", "linux", "terraform", "ansible",
    "frontend", "backend", "fullstack", "full-stack", "full stack",
}

_PHONE_RE = re.compile(
    r"(?:phone[:\s]*)?(\+?1?[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})"
)
_EMAIL_RE = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+")
_LINKEDIN_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/in/[\w-]+/?")
_GITHUB_RE = re.compile(r"https?://(?:www\.)?github\.com/[\w-]+/?")
_YOE_RE = re.compile(r"(\d+(?:\.\d+)?)\s+years?\s+(?:total\s+)?(?:of\s+)?experience", re.IGNORECASE)
_LOCATION_RE = re.compile(r"(?:based|located)\s+in\s+([A-Za-z\s,]+?)(?:\.|,|\n|$)", re.IGNORECASE)
_BLOCK_HEADER_RE = re.compile(r"^---\s*(.+?)\s*\(([^)]+)\)\s*---", re.MULTILINE)


def extract_from_file(path: str) -> List[RawCandidate]:
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
        return _parse_blocks(text)
    except Exception as e:
        logger.error("Notes extractor failed for %s: %s", path, e)
        return []


def _parse_blocks(text: str) -> List[RawCandidate]:
    headers = list(_BLOCK_HEADER_RE.finditer(text))
    if not headers:
        # No structured blocks; treat whole file as one candidate
        return [_parse_block(None, None, text)]

    blocks = []
    for i, match in enumerate(headers):
        start = match.end()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        name = match.group(1).strip()
        email = match.group(2).strip()
        block_text = text[start:end]
        blocks.append(_parse_block(name, email, block_text))
    return blocks


def _parse_block(name: Optional[str], email: Optional[str], text: str) -> RawCandidate:
    emails = list({email} if email else set())
    additional_emails = _EMAIL_RE.findall(text)
    for e in additional_emails:
        if e not in emails:
            emails.append(e)

    phones = list(dict.fromkeys(_PHONE_RE.findall(text)))

    linkedin = next(iter(_LINKEDIN_RE.findall(text)), None)
    github = next(iter(_GITHUB_RE.findall(text)), None)

    yoe_match = _YOE_RE.search(text)
    years = float(yoe_match.group(1)) if yoe_match else None

    # Extract skills by keyword matching (case-insensitive)
    text_lower = text.lower()
    found_skills = []
    for kw in sorted(_SKILL_KEYWORDS):
        pattern = r"\b" + re.escape(kw) + r"\b"
        if re.search(pattern, text_lower):
            found_skills.append(kw)

    loc_match = _LOCATION_RE.search(text)
    location = loc_match.group(1).strip().rstrip(".") if loc_match else None

    return RawCandidate(
        source_name=SOURCE,
        source_confidence=CONFIDENCE,
        full_name=name,
        emails=emails,
        phones=phones,
        location_freeform=location,
        linkedin_url=linkedin,
        github_url=github,
        years_experience=years,
        skills=found_skills,
    )
