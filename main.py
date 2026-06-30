#!/usr/bin/env python3
"""CLI entry point for the Multi-Source Candidate Data Transformer.

Usage:
    python main.py --sources candidates.csv ats_export.json recruiter_notes.txt \\
                   [--config configs/custom_config.json] \\
                   [--output outputs/result.json] \\
                   [--offline] \\
                   [--github alicejohnson,charlieb]
"""
import argparse
import json
import logging
import sys
from pathlib import Path

from transformer.pipeline import run

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s  %(name)s  %(message)s",
    stream=sys.stderr,
)


def main():
    parser = argparse.ArgumentParser(
        description="Multi-Source Candidate Data Transformer"
    )
    parser.add_argument(
        "--sources", nargs="+", required=True, metavar="FILE",
        help="Input source files (CSV, JSON, TXT)"
    )
    parser.add_argument(
        "--config", metavar="FILE",
        help="Path to projection config JSON (omit for full canonical output)"
    )
    parser.add_argument(
        "--output", metavar="FILE",
        help="Write JSON output to this file instead of stdout"
    )
    parser.add_argument(
        "--github", metavar="USERS",
        help="Comma-separated GitHub usernames to fetch live"
    )
    parser.add_argument(
        "--offline", action="store_true",
        help="Skip all live API calls (useful for testing)"
    )
    parser.add_argument(
        "--pretty", action="store_true", default=True,
        help="Pretty-print JSON output (default: true)"
    )
    args = parser.parse_args()

    # Load config
    config = {}
    if args.config:
        try:
            with open(args.config, encoding="utf-8") as f:
                config = json.load(f)
        except Exception as e:
            print(f"ERROR: Could not load config {args.config}: {e}", file=sys.stderr)
            sys.exit(1)

    # GitHub usernames
    github_users = [u.strip() for u in args.github.split(",")] if args.github else None

    # Run pipeline
    results = run(
        source_paths=args.sources,
        config=config,
        github_usernames=github_users,
        offline=args.offline,
    )

    output_json = json.dumps(results, indent=2 if args.pretty else None, default=str)

    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output_json)
        print(f"Wrote {len(results)} profile(s) to {args.output}", file=sys.stderr)
    else:
        print(output_json)


if __name__ == "__main__":
    main()
