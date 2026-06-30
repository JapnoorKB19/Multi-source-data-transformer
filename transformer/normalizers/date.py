import re
from datetime import datetime
from typing import Optional


_MONTH_MAP = {
    "jan": "01", "feb": "02", "mar": "03", "apr": "04",
    "may": "05", "jun": "06", "jul": "07", "aug": "08",
    "sep": "09", "oct": "10", "nov": "11", "dec": "12",
}

_PATTERNS = [
    (r"^(\d{4})-(\d{2})$", lambda m: f"{m.group(1)}-{m.group(2)}"),
    (r"^(\d{4})/(\d{2})$", lambda m: f"{m.group(1)}-{m.group(2)}"),
    (r"^(\d{4})$", lambda m: f"{m.group(1)}-01"),
    (r"^(\d{4})-(\d{2})-\d{2}$", lambda m: f"{m.group(1)}-{m.group(2)}"),
    (r"^(\w{3})\s+(\d{4})$", lambda m: f"{m.group(2)}-{_MONTH_MAP.get(m.group(1).lower(), '01')}"),
    (r"^(\d{1,2})/(\d{4})$", lambda m: f"{m.group(2)}-{int(m.group(1)):02d}"),
]


def to_yyyy_mm(raw: Optional[str]) -> Optional[str]:
    """Normalize a date string to YYYY-MM. Returns None if unrecognized."""
    if not raw:
        return None
    raw = str(raw).strip()
    if raw.lower() in ("present", "current", "now", ""):
        return None  # open-ended end date stays None
    for pattern, formatter in _PATTERNS:
        m = re.match(pattern, raw, re.IGNORECASE)
        if m:
            result = formatter(m)
            # Validate month range
            parts = result.split("-")
            if len(parts) == 2 and 1 <= int(parts[1]) <= 12:
                return result
    return None
