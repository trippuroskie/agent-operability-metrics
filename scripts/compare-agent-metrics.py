#!/usr/bin/env python3
"""Compare two agent metrics snapshots and emit deltas."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, help="Path to the baseline JSON file.")
    parser.add_argument("--after", required=True, help="Path to the newer JSON file.")
    parser.add_argument("--out", help="Optional path to write the comparison JSON.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    return parser.parse_args()


def read_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text())


def compare_values(before: Any, after: Any) -> Any:
    if isinstance(before, dict) and isinstance(after, dict):
        keys = sorted(set(before) | set(after))
        return {
            key: compare_values(before.get(key), after.get(key))
            for key in keys
            if before.get(key) != after.get(key)
        }

    if isinstance(before, (int, float)) and isinstance(after, (int, float)):
        return {
            "before": before,
            "after": after,
            "delta": after - before,
        }

    return {
        "before": before,
        "after": after,
    }


def build_summary(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    before_truth = before.get("reliability", {}).get("command_truthfulness_score")
    after_truth = after.get("reliability", {}).get("command_truthfulness_score")
    before_dupes = before.get("legibility", {}).get("duplicate_source_pairs", {}).get("count")
    after_dupes = after.get("legibility", {}).get("duplicate_source_pairs", {}).get("count")
    before_noise = before.get("legibility", {}).get("search_noise_ratio")
    after_noise = after.get("legibility", {}).get("search_noise_ratio")

    return {
        "before_sha": before.get("repo", {}).get("git_sha"),
        "after_sha": after.get("repo", {}).get("git_sha"),
        "command_truthfulness_delta": None if before_truth is None or after_truth is None else after_truth - before_truth,
        "duplicate_source_pairs_delta": None if before_dupes is None or after_dupes is None else after_dupes - before_dupes,
        "search_noise_ratio_delta": None if before_noise is None or after_noise is None else after_noise - before_noise,
    }


def main() -> int:
    args = parse_args()
    before = read_json(args.before)
    after = read_json(args.after)

    comparison = {
        "summary": build_summary(before, after),
        "changes": compare_values(before, after),
    }

    output = json.dumps(comparison, indent=2 if args.pretty else None, sort_keys=False)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
