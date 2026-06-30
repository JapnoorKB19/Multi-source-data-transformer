import re
import pycountry
from typing import Optional, Dict


_US_STATE_ABBR = {s.code.split("-")[1]: s.name for s in pycountry.subdivisions if s.country_code == "US"}
_COUNTRY_ALIASES = {
    "usa": "US", "united states": "US", "united states of america": "US",
    "uk": "GB", "united kingdom": "GB", "england": "GB",
    "india": "IN", "canada": "CA", "australia": "AU",
    "germany": "DE", "france": "FR", "singapore": "SG",
}


def _lookup_country(raw: str) -> Optional[str]:
    if not raw:
        return None
    raw = raw.strip()
    # Direct ISO alpha-2
    if len(raw) == 2:
        c = pycountry.countries.get(alpha_2=raw.upper())
        if c:
            return c.alpha_2
    # Alias map
    lower = raw.lower()
    if lower in _COUNTRY_ALIASES:
        return _COUNTRY_ALIASES[lower]
    # pycountry fuzzy search
    try:
        results = pycountry.countries.search_fuzzy(raw)
        if results:
            return results[0].alpha_2
    except LookupError:
        pass
    return None


def normalize_location(city: Optional[str] = None, region: Optional[str] = None,
                        country: Optional[str] = None, freeform: Optional[str] = None) -> Dict:
    """Return {city, region, country} with ISO country code. Parses freeform if given."""
    if freeform and not (city or region or country):
        parts = [p.strip() for p in freeform.split(",")]
        if len(parts) >= 3:
            city = parts[0]
            region = parts[1]
            country = ",".join(parts[2:]).strip()
        elif len(parts) == 2:
            city = parts[0]
            country = parts[1]
        elif len(parts) == 1:
            country = parts[0]

    iso_country = _lookup_country(country) if country else None
    return {
        "city": city.strip() if city else None,
        "region": region.strip() if region else None,
        "country": iso_country,
    }
