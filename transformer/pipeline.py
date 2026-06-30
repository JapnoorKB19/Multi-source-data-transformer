"""Top-level pipeline orchestrator.

Detect sources → extract RawCandidates → normalize → merge → project → validate.
"""
import json
import logging
import os
from dataclasses import asdict
from pathlib import Path
from typing import Optional, List, Dict

from .extractors import csv_extractor, ats_json_extractor, github_extractor, notes_extractor
from .merger import merge
from .projector import project

logger = logging.getLogger(__name__)


def _detect_source_type(path: str) -> Optional[str]:
    ext = Path(path).suffix.lower()
    name = Path(path).name.lower()
    if ext == ".csv":
        return "csv"
    if ext == ".json":
        return "ats_json"
    if ext == ".txt":
        if "github" in name:
            return "github"
        return "notes"
    return None


def run(
    source_paths: List[str],
    config: Optional[Dict] = None,
    github_usernames: Optional[List[str]] = None,
    offline: bool = False,
) -> List[Dict]:
    """
    Run the full pipeline.

    Parameters
    ----------
    source_paths    : list of file paths to ingest (CSV, JSON, TXT)
    config          : optional projection config dict
    github_usernames: explicit GitHub usernames to fetch (overrides file detection)
    offline         : skip live GitHub API calls

    Returns
    -------
    List of projected output dicts, one per unique candidate.
    """
    all_raw = []

    for path in source_paths:
        src_type = _detect_source_type(path)
        logger.info("Processing %s as %s", path, src_type)

        if src_type == "csv":
            all_raw.extend(csv_extractor.extract(path))
        elif src_type == "ats_json":
            all_raw.extend(ats_json_extractor.extract(path))
        elif src_type == "notes":
            all_raw.extend(notes_extractor.extract_from_file(path))
        elif src_type == "github" and not offline:
            all_raw.extend(github_extractor.extract_from_file(path))
        else:
            logger.warning("Unrecognized source type for %s — skipping", path)

    # Live GitHub fetches
    if github_usernames and not offline:
        for uname in github_usernames:
            rec = github_extractor.extract_by_username(uname)
            if rec:
                all_raw.append(rec)

    if not all_raw:
        logger.warning("No records extracted from any source")
        return []

    profiles = merge(all_raw)
    results = []
    for profile in profiles:
        try:
            projected = project(profile, config or {})
            results.append(projected)
        except ValueError as e:
            logger.error("Projection failed for %s: %s", profile.candidate_id, e)

    return results
