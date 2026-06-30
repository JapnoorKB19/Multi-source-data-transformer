"""Unit tests for normalizer modules."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transformer.normalizers.phone import to_e164
from transformer.normalizers.date import to_yyyy_mm
from transformer.normalizers.location import normalize_location
from transformer.normalizers.skills import canonicalize_skill, canonicalize_skills


class TestPhoneNormalizer:
    def test_e164_already_formatted(self):
        assert to_e164("+14155552671") == "+14155552671"

    def test_us_local_format(self):
        assert to_e164("(415) 555-2671") == "+14155552671"

    def test_dashes(self):
        assert to_e164("415-555-2671") == "+14155552671"

    def test_digits_only(self):
        assert to_e164("4155552671") == "+14155552671"

    def test_uk_number(self):
        result = to_e164("+442071234567")
        assert result == "+442071234567"

    def test_invalid_returns_none(self):
        assert to_e164("BADPHONE") is None

    def test_empty_returns_none(self):
        assert to_e164("") is None
        assert to_e164(None) is None

    def test_too_short_returns_none(self):
        assert to_e164("000") is None


class TestDateNormalizer:
    def test_already_yyyy_mm(self):
        assert to_yyyy_mm("2020-03") == "2020-03"

    def test_yyyy_mm_dd(self):
        assert to_yyyy_mm("2020-03-15") == "2020-03"

    def test_year_only(self):
        assert to_yyyy_mm("2017") == "2017-01"

    def test_month_year(self):
        assert to_yyyy_mm("Jan 2021") == "2021-01"
        assert to_yyyy_mm("dec 2019") == "2019-12"

    def test_present_returns_none(self):
        assert to_yyyy_mm("present") is None
        assert to_yyyy_mm("Current") is None

    def test_none_input(self):
        assert to_yyyy_mm(None) is None

    def test_empty_returns_none(self):
        assert to_yyyy_mm("") is None


class TestLocationNormalizer:
    def test_us_iso(self):
        loc = normalize_location(country="US")
        assert loc["country"] == "US"

    def test_full_name_lookup(self):
        loc = normalize_location(country="United States")
        assert loc["country"] == "US"

    def test_alias_uk(self):
        loc = normalize_location(country="UK")
        assert loc["country"] == "GB"

    def test_freeform_three_parts(self):
        loc = normalize_location(freeform="San Francisco, CA, USA")
        assert loc["city"] == "San Francisco"
        assert loc["region"] == "CA"
        assert loc["country"] == "US"

    def test_freeform_two_parts(self):
        loc = normalize_location(freeform="London, UK")
        assert loc["city"] == "London"
        assert loc["country"] == "GB"

    def test_unknown_country_is_none(self):
        loc = normalize_location(country="NotARealCountry12345")
        assert loc["country"] is None


class TestSkillNormalizer:
    def test_python_variants(self):
        assert canonicalize_skill("python") == "Python"
        assert canonicalize_skill("Python3") == "Python"
        assert canonicalize_skill("py") == "Python"

    def test_golang(self):
        assert canonicalize_skill("golang") == "Go"
        assert canonicalize_skill("Go") == "Go"

    def test_kubernetes(self):
        assert canonicalize_skill("k8s") == "Kubernetes"

    def test_aws_canonical(self):
        assert canonicalize_skill("AWS") == "AWS"

    def test_unknown_skill_titlecase(self):
        assert canonicalize_skill("custom-lib") == "Custom-Lib"

    def test_deduplication(self):
        skills = canonicalize_skills(["Python", "python", "py", "Go", "golang"])
        assert skills == ["Python", "Go"]

    def test_empty_list(self):
        assert canonicalize_skills([]) == []


if __name__ == "__main__":
    import unittest
    # Run as plain script
    import pytest
    pytest.main([__file__, "-v"])
