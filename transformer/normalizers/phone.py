import phonenumbers
from phonenumbers import NumberParseException
from typing import Optional


def to_e164(raw: str, default_region: str = "US") -> Optional[str]:
    """Parse a phone string into E.164 format. Returns None if unparseable."""
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    try:
        parsed = phonenumbers.parse(raw, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except NumberParseException:
        pass
    return None
