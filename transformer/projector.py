"""Projects a CanonicalProfile to a custom output shape driven by a runtime config.

Config structure:
  {
    "fields": [
      { "path": "output_key", "from": "canonical.path", "type": "string", "required": true,
        "normalize": "E164" | "canonical" },
      ...
    ],
    "include_confidence": true | false,
    "include_provenance": true | false,
    "on_missing": "null" | "omit" | "error"
  }

Path resolution supports:
  - Simple key:          "full_name"
  - Nested:              "location.city"
  - Array index:         "emails[0]"
  - Array map to field:  "skills[].name"
"""
import re
import logging
from dataclasses import asdict
from typing import Optional, Dict, Any
from .merger import CanonicalProfile
from .normalizers.phone import to_e164
from .normalizers.skills import canonicalize_skill

logger = logging.getLogger(__name__)

_INDEX_RE = re.compile(r"^(\w+)\[(\d+)\]$")
_MAP_RE = re.compile(r"^(\w+)\[\]\.(\w+)$")


def _resolve_path(profile_dict: dict, path: str):
    """Walk a dotted path with optional array access into profile_dict."""
    # Array map must be tried on the full path before splitting on "."
    # e.g. "skills[].name" — the [] and sub-field are one logical token
    m_map = _MAP_RE.match(path)
    if m_map:
        arr_key, sub_field = m_map.group(1), m_map.group(2)
        arr = profile_dict.get(arr_key)
        if not isinstance(arr, list):
            return []
        return [item.get(sub_field) for item in arr if isinstance(item, dict)]

    parts = path.split(".", 1)
    key = parts[0]
    rest = parts[1] if len(parts) > 1 else None

    # Array index: e.g. "emails[0]"
    m_idx = _INDEX_RE.match(key)
    if m_idx:
        arr_key, idx = m_idx.group(1), int(m_idx.group(2))
        arr = profile_dict.get(arr_key)
        if not isinstance(arr, list) or idx >= len(arr):
            return None
        val = arr[idx]
        return _resolve_path(val, rest) if rest and isinstance(val, dict) else val

    val = profile_dict.get(key)
    if rest is None:
        return val
    if isinstance(val, dict):
        return _resolve_path(val, rest)
    return None


def _apply_normalize(val: Any, normalize: Optional[str]) -> Any:
    if not normalize or val is None:
        return val
    norm = normalize.upper()
    if norm == "E164":
        if isinstance(val, list):
            return [to_e164(v) or v for v in val]
        return to_e164(str(val)) or val
    if norm == "CANONICAL":
        if isinstance(val, list):
            return [canonicalize_skill(v) for v in val]
        return canonicalize_skill(str(val))
    return val


def project(profile: CanonicalProfile, config: dict) -> dict:
    """Apply a projection config to a CanonicalProfile and return the output dict."""
    on_missing = config.get("on_missing", "null")
    include_confidence = config.get("include_confidence", True)
    include_provenance = config.get("include_provenance", True)
    fields_cfg = config.get("fields")

    profile_dict = asdict(profile)

    # Default projection: return the full canonical profile
    if not fields_cfg:
        out = dict(profile_dict)
        if not include_confidence:
            out.pop("overall_confidence", None)
            out["skills"] = [{k: v for k, v in s.items() if k != "confidence"}
                             for s in out.get("skills", [])]
        if not include_provenance:
            out.pop("provenance", None)
        return out

    out = {}
    errors = []

    for field_def in fields_cfg:
        output_path = field_def.get("path")
        from_path = field_def.get("from", output_path)
        required = field_def.get("required", False)
        normalize = field_def.get("normalize")
        expected_type = field_def.get("type", "string")

        if not output_path:
            continue

        val = _resolve_path(profile_dict, from_path)
        val = _apply_normalize(val, normalize)

        if val is None or (isinstance(val, list) and len(val) == 0):
            if required:
                if on_missing == "error":
                    errors.append(f"Required field '{output_path}' is missing")
                    continue
                elif on_missing == "omit":
                    continue
                # else: null
            if on_missing == "omit" and val is None:
                continue
            out[output_path] = None
        else:
            out[output_path] = val

    if errors:
        raise ValueError("Projection validation failed: " + "; ".join(errors))

    if include_confidence:
        out["overall_confidence"] = profile.overall_confidence

    return out
