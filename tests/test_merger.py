"""Tests for merge, conflict resolution, and edge cases."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transformer.extractors.base import RawCandidate
from transformer.merger import merge, _group_records


def _make_raw(source, conf, name=None, emails=None, phones=None, skills=None,
              headline=None, yoe=None, location_freeform=None):
    return RawCandidate(
        source_name=source,
        source_confidence=conf,
        full_name=name,
        emails=emails or [],
        phones=phones or [],
        skills=skills or [],
        headline=headline,
        years_experience=yoe,
        location_freeform=location_freeform,
    )


class TestGrouping:
    def test_same_email_same_group(self):
        r1 = _make_raw("csv", 0.85, name="Alice", emails=["alice@example.com"])
        r2 = _make_raw("ats_json", 0.90, name="Alice J.", emails=["alice@example.com"])
        groups = _group_records([r1, r2])
        assert len(groups) == 1

    def test_different_emails_different_groups(self):
        r1 = _make_raw("csv", 0.85, emails=["alice@example.com"])
        r2 = _make_raw("csv", 0.85, emails=["bob@example.com"])
        groups = _group_records([r1, r2])
        assert len(groups) == 2

    def test_same_name_no_email_same_group(self):
        r1 = _make_raw("notes", 0.70, name="Alice Johnson")
        r2 = _make_raw("github", 0.80, name="Alice Johnson")
        groups = _group_records([r1, r2])
        assert len(groups) == 1

    def test_no_email_no_name_separate_groups(self):
        r1 = _make_raw("csv", 0.85)
        r2 = _make_raw("csv", 0.85)
        groups = _group_records([r1, r2])
        assert len(groups) == 2


class TestMerge:
    def test_higher_priority_source_wins_scalar(self):
        """ATS (0.90) should win over CSV (0.85) for name."""
        r_csv = _make_raw("recruiter_csv", 0.85, name="Ali Johnson", emails=["a@b.com"])
        r_ats = _make_raw("ats_json", 0.90, name="Alice Johnson", emails=["a@b.com"])
        profiles = merge([r_csv, r_ats])
        assert len(profiles) == 1
        assert profiles[0].full_name == "Alice Johnson"

    def test_phone_normalized_to_e164(self):
        r = _make_raw("csv", 0.85, emails=["a@b.com"], phones=["(415) 555-2671"])
        profiles = merge([r])
        assert profiles[0].phones == ["+14155552671"]

    def test_skills_union_across_sources(self):
        r1 = _make_raw("csv", 0.85, emails=["a@b.com"], skills=["Python", "Go"])
        r2 = _make_raw("ats_json", 0.90, emails=["a@b.com"], skills=["Python", "AWS"])
        profiles = merge([r1, r2])
        skill_names = [s["name"] for s in profiles[0].skills]
        assert "Python" in skill_names
        assert "Go" in skill_names
        assert "AWS" in skill_names
        # No duplicates
        assert len([s for s in skill_names if s == "Python"]) == 1

    def test_missing_source_does_not_crash(self):
        """A record with no email, no name should still produce a profile."""
        r = _make_raw("csv", 0.85, skills=["Python"])
        profiles = merge([r])
        assert len(profiles) == 1

    def test_invalid_email_excluded(self):
        r = _make_raw("csv", 0.85, emails=["not-an-email", "valid@email.com"])
        profiles = merge([r])
        assert profiles[0].emails == ["valid@email.com"]

    def test_candidate_id_stable(self):
        """Same email always produces same candidate_id."""
        r1 = _make_raw("csv", 0.85, emails=["stable@email.com"])
        r2 = _make_raw("csv", 0.85, emails=["stable@email.com"])
        p1 = merge([r1])[0]
        p2 = merge([r2])[0]
        assert p1.candidate_id == p2.candidate_id

    def test_overall_confidence_populated(self):
        r = _make_raw("ats_json", 0.90, name="Alice", emails=["a@b.com"], yoe=5.0)
        profiles = merge([r])
        assert 0.0 < profiles[0].overall_confidence <= 1.0

    def test_provenance_populated(self):
        r = _make_raw("ats_json", 0.90, name="Alice", emails=["a@b.com"])
        profiles = merge([r])
        fields = [p["field"] for p in profiles[0].provenance]
        assert "full_name" in fields
        assert "emails" in fields


class TestEdgeCases:
    def test_empty_input(self):
        profiles = merge([])
        assert profiles == []

    def test_garbage_phone_yields_no_phone(self):
        r = _make_raw("csv", 0.85, emails=["a@b.com"], phones=["000", "BADPHONE"])
        profiles = merge([r])
        assert profiles[0].phones == []

    def test_all_null_record(self):
        """Record with nothing should not crash, just produce sparse profile."""
        r = RawCandidate(source_name="csv", source_confidence=0.5)
        profiles = merge([r])
        assert len(profiles) == 1
        assert profiles[0].full_name is None


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
