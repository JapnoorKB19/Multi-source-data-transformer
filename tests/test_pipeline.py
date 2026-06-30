"""Integration tests: pipeline end-to-end with sample fixtures."""
import sys
import os
import json
import tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from transformer.pipeline import run

SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_inputs")
CSV_PATH = os.path.join(SAMPLE_DIR, "candidates.csv")
ATS_PATH = os.path.join(SAMPLE_DIR, "ats_export.json")
NOTES_PATH = os.path.join(SAMPLE_DIR, "recruiter_notes.txt")


class TestPipelineOffline:
    """Run with --offline so no live GitHub calls are needed."""

    def test_run_csv_only(self):
        results = run([CSV_PATH], offline=True)
        assert len(results) > 0
        for r in results:
            # Every profile has a candidate_id
            assert "candidate_id" in r

    def test_run_ats_only(self):
        results = run([ATS_PATH], offline=True)
        assert len(results) > 0

    def test_run_notes_only(self):
        results = run([NOTES_PATH], offline=True)
        assert len(results) > 0

    def test_run_combined_sources(self):
        results = run([CSV_PATH, ATS_PATH, NOTES_PATH], offline=True)
        # Alice appears in all three sources — should be merged into one
        alice_profiles = [r for r in results
                         if r.get("full_name") == "Alice Johnson"]
        assert len(alice_profiles) == 1, "Alice should be deduplicated to one profile"

    def test_alice_phones_e164(self):
        results = run([CSV_PATH, ATS_PATH], offline=True)
        alice = next((r for r in results if r.get("full_name") == "Alice Johnson"), None)
        assert alice is not None
        for phone in alice.get("phones", []):
            assert phone.startswith("+"), f"Phone not in E.164: {phone}"

    def test_alice_skills_populated(self):
        results = run([ATS_PATH], offline=True)
        alice = next((r for r in results if r.get("full_name") == "Alice Johnson"), None)
        assert alice is not None
        assert len(alice.get("skills", [])) > 0

    def test_custom_config_projection(self):
        config = {
            "fields": [
                {"path": "full_name", "type": "string", "required": True},
                {"path": "primary_email", "from": "emails[0]", "type": "string", "required": True},
                {"path": "skills", "from": "skills[].name", "type": "string[]"},
            ],
            "include_confidence": True,
            "include_provenance": False,
            "on_missing": "null",
        }
        results = run([ATS_PATH], config=config, offline=True)
        for r in results:
            assert "full_name" in r
            assert "primary_email" in r
            assert "provenance" not in r  # provenance toggled off

    def test_missing_required_field_with_error_mode(self):
        """A candidate with no email should raise when on_missing=error and email required."""
        config = {
            "fields": [
                {"path": "primary_email", "from": "emails[0]", "type": "string", "required": True},
            ],
            "on_missing": "error",
        }
        # ATS record 3 has invalid email → no email after validation
        # Run should not crash the whole pipeline — bad profiles logged, good ones returned
        results = run([ATS_PATH], config=config, offline=True)
        # At least Alice and Bob have valid emails
        assert len(results) >= 2

    def test_garbage_source_does_not_crash(self):
        """A file with garbage content should be handled gracefully."""
        with tempfile.NamedTemporaryFile(suffix=".json", mode="w", delete=False) as f:
            f.write("NOT VALID JSON {{{{")
            fname = f.name
        try:
            results = run([CSV_PATH, fname], offline=True)
            # CSV still processes fine
            assert len(results) > 0
        finally:
            os.unlink(fname)

    def test_empty_csv_no_crash(self):
        with tempfile.NamedTemporaryFile(suffix=".csv", mode="w", delete=False) as f:
            f.write("name,email,phone\n")  # header only, no rows
            fname = f.name
        try:
            results = run([fname], offline=True)
            assert results == []
        finally:
            os.unlink(fname)


class TestGoldProfile:
    """Compare Alice Johnson's merged profile against expected values."""

    def test_alice_gold_profile(self):
        results = run([CSV_PATH, ATS_PATH, NOTES_PATH], offline=True)
        alice = next((r for r in results if r.get("full_name") == "Alice Johnson"), None)
        assert alice is not None, "Alice Johnson profile not found"

        # Email should contain her canonical address
        assert "alice.johnson@email.com" in alice.get("emails", [])

        # At least one E.164 phone
        phones = alice.get("phones", [])
        assert any(p.startswith("+1415") for p in phones), f"Expected US phone, got {phones}"

        # Location should resolve to US
        loc = alice.get("location", {})
        assert loc.get("country") == "US", f"Expected US country, got {loc}"

        # Skills from ATS
        skill_names = [s["name"] for s in alice.get("skills", [])]
        assert "Python" in skill_names
        assert "Kubernetes" in skill_names

        # Experience from ATS
        exp = alice.get("experience", [])
        assert any(e.get("company") == "TechCorp" for e in exp)

        # Provenance present
        assert len(alice.get("provenance", [])) > 0

        # Overall confidence reasonable
        conf = alice.get("overall_confidence", 0)
        assert 0.5 <= conf <= 1.0


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
