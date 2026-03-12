#!/usr/bin/env python3
"""Collect repeatable agent-native codebase metrics.

The script is config-driven so the same collector can be reused across repos by
swapping `agent-metrics.config.json`.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any


TS_EXTENSIONS = {".ts", ".tsx"}
JS_EXTENSIONS = {".js", ".jsx"}
CODE_EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".py", ".sh"}


@dataclass
class CommandResult:
    name: str
    command: str
    cwd: str
    exit_code: int | None
    duration_ms: int
    timed_out: bool
    stdout_preview: str
    stderr_preview: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default="agent-metrics.config.json",
        help="Path to the repo metrics config file.",
    )
    parser.add_argument(
        "--repo-root",
        default=".",
        help="Repository root to analyze.",
    )
    parser.add_argument(
        "--out",
        help="Optional file path to write JSON output.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output.",
    )
    return parser.parse_args()


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


def git_output(repo_root: Path, args: list[str]) -> str:
    return subprocess.check_output(["git", *args], cwd=repo_root, text=True).strip()


def get_tracked_files(repo_root: Path) -> list[PurePosixPath]:
    output = git_output(repo_root, ["ls-files"])
    if not output:
        return []
    return [PurePosixPath(line) for line in output.splitlines() if line.strip()]


def expand_braces(pattern: str) -> list[str]:
    start = pattern.find("{")
    if start == -1:
        return [pattern]

    end = pattern.find("}", start)
    if end == -1:
        return [pattern]

    prefix = pattern[:start]
    suffix = pattern[end + 1 :]
    options = [option.strip() for option in pattern[start + 1 : end].split(",") if option.strip()]

    expanded: list[str] = []
    for option in options:
        expanded.extend(expand_braces(prefix + option + suffix))
    return expanded


def matches_glob(path: PurePosixPath, pattern: str) -> bool:
    normalized = pattern.strip()
    if not normalized:
        return False
    path_text = path.as_posix()
    return any(fnmatch.fnmatchcase(path_text, candidate) for candidate in expand_braces(normalized))


def path_under_root(path: PurePosixPath, root: str) -> bool:
    root_path = PurePosixPath(root)
    return path.parts[: len(root_path.parts)] == root_path.parts


def read_text_safe(path: Path) -> str:
    try:
        return path.read_text(errors="ignore")
    except Exception:
        return ""


def is_noise_file(path: PurePosixPath, config: dict[str, Any]) -> bool:
    return any(matches_glob(path, pattern) for pattern in config.get("noise_globs", {}).values())


def count_line_breaks(path: Path) -> int:
    text = read_text_safe(path)
    if not text:
        return 0
    return text.count("\n") + 1


def file_exists(repo_root: Path, rel_path: str) -> bool:
    return (repo_root / rel_path).exists()


def run_command(repo_root: Path, spec: dict[str, Any]) -> CommandResult:
    cwd = spec.get("cwd", ".")
    command = spec["command"]
    timeout = int(spec.get("timeout_seconds", 120))
    started = time.time()
    try:
        completed = subprocess.run(
            command,
            cwd=repo_root / cwd,
            shell=True,
            text=True,
            capture_output=True,
            timeout=timeout,
            env=os.environ.copy(),
        )
        return CommandResult(
            name=spec["name"],
            command=command,
            cwd=cwd,
            exit_code=completed.returncode,
            duration_ms=int((time.time() - started) * 1000),
            timed_out=False,
            stdout_preview=completed.stdout[-1000:],
            stderr_preview=completed.stderr[-1000:],
        )
    except subprocess.TimeoutExpired as error:
        return CommandResult(
            name=spec["name"],
            command=command,
            cwd=cwd,
            exit_code=None,
            duration_ms=int((time.time() - started) * 1000),
            timed_out=True,
            stdout_preview=(error.stdout or "")[-1000:],
            stderr_preview=(error.stderr or "")[-1000:],
        )


def collect_inventory(repo_root: Path, tracked_files: list[PurePosixPath]) -> dict[str, Any]:
    suffix_counter = Counter(path.suffix for path in tracked_files)
    return {
        "tracked_files": len(tracked_files),
        "tracked_markdown_files": suffix_counter[".md"],
        "tracked_typescript_files": suffix_counter[".ts"] + suffix_counter[".tsx"],
        "tracked_javascript_files": suffix_counter[".js"] + suffix_counter[".jsx"],
        "tracked_test_files": sum(1 for path in tracked_files if ".test." in path.name),
    }


def collect_legibility(
    repo_root: Path,
    config: dict[str, Any],
    tracked_files: list[PurePosixPath],
) -> dict[str, Any]:
    authoritative_roots = config.get("authoritative_roots", [])
    authoritative_files = sum(
        1 for path in tracked_files if any(path_under_root(path, root) for root in authoritative_roots)
    )

    noise_counts: dict[str, int] = {}
    for name, pattern in config.get("noise_globs", {}).items():
        noise_counts[name] = sum(1 for path in tracked_files if matches_glob(path, pattern))

    total_noise_files = sum(noise_counts.values())
    duplicate_pairs = collect_duplicate_source_pairs(config, tracked_files)
    required_docs = config.get("required_docs", [])
    required_docs_present = [path for path in required_docs if file_exists(repo_root, path)]

    boundary_violations = {
        name: sum(1 for path in tracked_files if matches_glob(path, pattern))
        for name, pattern in config.get("boundary_violation_globs", {}).items()
    }

    doc_drift_findings = []
    for check in config.get("doc_drift_checks", []):
        matched_files = []
        patterns = [re.compile(pattern, re.IGNORECASE) for pattern in check.get("patterns", [])]
        for path in tracked_files:
            if not matches_glob(path, check["file_glob"]):
                continue
            text = read_text_safe(repo_root / path)
            if any(pattern.search(text) for pattern in patterns):
                matched_files.append(path.as_posix())
        doc_drift_findings.append(
            {
                "name": check["name"],
                "match_count": len(matched_files),
                "matching_files": matched_files[:25],
            }
        )

    return {
        "authoritative_surface_ratio": round(authoritative_files / max(len(tracked_files), 1), 4),
        "authoritative_file_count": authoritative_files,
        "search_noise_ratio": round(total_noise_files / max(len(tracked_files), 1), 4),
        "noise_counts": noise_counts,
        "duplicate_source_pairs": {
            "count": len(duplicate_pairs),
            "examples": duplicate_pairs[:25],
        },
        "required_docs": {
            "required_count": len(required_docs),
            "present_count": len(required_docs_present),
            "missing": [path for path in required_docs if path not in required_docs_present],
        },
        "boundary_purity_violations": {
            "total": sum(boundary_violations.values()),
            "by_rule": boundary_violations,
        },
        "documentation_drift": {
            "total_matches": sum(item["match_count"] for item in doc_drift_findings),
            "checks": doc_drift_findings,
        },
    }


def collect_duplicate_source_pairs(
    config: dict[str, Any], tracked_files: list[PurePosixPath]
) -> list[str]:
    pairs: list[str] = []
    duplicate_roots = config.get("duplicate_source_roots", [])
    for root in duplicate_roots:
        ts_files: set[str] = set()
        js_files: set[str] = set()
        root_path = PurePosixPath(root)
        for path in tracked_files:
            if path.parts[: len(root_path.parts)] != root_path.parts:
                continue
            suffix = path.suffix
            stem = path.with_suffix("")
            if suffix in TS_EXTENSIONS:
                ts_files.add(stem.as_posix())
            elif suffix in JS_EXTENSIONS:
                js_files.add(stem.as_posix())
        pairs.extend(sorted(ts_files & js_files))
    return sorted(set(pairs))


def collect_enforcement(repo_root: Path, config: dict[str, Any]) -> dict[str, Any]:
    manifests = config.get("package_manifests", [])
    script_counts: dict[str, int] = {}
    package_script_presence = {
        "has_build": 0,
        "has_lint": 0,
        "has_test": 0,
    }

    for manifest_path in manifests:
        abs_path = repo_root / manifest_path
        if not abs_path.exists():
            continue
        package_data = read_json(abs_path)
        scripts = package_data.get("scripts", {})
        script_counts[manifest_path] = len(scripts)
        if "build" in scripts:
            package_script_presence["has_build"] += 1
        if "lint" in scripts:
            package_script_presence["has_lint"] += 1
        if "test" in scripts:
            package_script_presence["has_test"] += 1

    enforcement_glob_counts = {
        name: sum(1 for path in get_tracked_files(repo_root) if matches_glob(path, pattern))
        for name, pattern in config.get("enforcement_globs", {}).items()
    }

    return {
        "package_script_counts": script_counts,
        "packages_with_build_script": package_script_presence["has_build"],
        "packages_with_lint_script": package_script_presence["has_lint"],
        "packages_with_test_script": package_script_presence["has_test"],
        "enforcement_glob_counts": enforcement_glob_counts,
    }


def collect_reliability(
    repo_root: Path,
    config: dict[str, Any],
    tracked_files: list[PurePosixPath],
) -> dict[str, Any]:
    command_results = [run_command(repo_root, spec) for spec in config.get("truth_commands", [])]
    successful = sum(1 for result in command_results if result.exit_code == 0)
    total = len(command_results)

    test_counts = {
        name: sum(1 for path in tracked_files if matches_glob(path, pattern))
        for name, pattern in config.get("test_globs", {}).items()
    }

    return {
        "command_truthfulness_score": round(successful / max(total, 1), 4),
        "truth_commands": [result.__dict__ for result in command_results],
        "test_file_counts": test_counts,
    }


def collect_changeability(
    repo_root: Path,
    config: dict[str, Any],
    tracked_files: list[PurePosixPath],
) -> dict[str, Any]:
    source_extensions = set(config.get("source_file_extensions", []))
    active_code_roots = config.get("active_code_roots", [])
    oversized_thresholds = sorted(int(value) for value in config.get("oversized_thresholds", []))

    oversized_counts = {str(threshold): 0 for threshold in oversized_thresholds}
    largest_files: list[tuple[int, str]] = []
    console_calls = 0
    safeparse_calls = 0
    files_importing_zod = 0

    for path in tracked_files:
        if path.suffix not in source_extensions:
            continue
        if is_noise_file(path, config):
            continue

        abs_path = repo_root / path
        line_count = count_line_breaks(abs_path)
        for threshold in oversized_thresholds:
            if line_count > threshold:
                oversized_counts[str(threshold)] += 1
        largest_files.append((line_count, path.as_posix()))

        if not any(path_under_root(path, root) for root in active_code_roots):
            continue
        if path.suffix not in CODE_EXTENSIONS:
            continue

        text = read_text_safe(abs_path)
        console_calls += len(re.findall(r"\bconsole\.(log|error|warn|info|debug)\s*\(", text))
        safeparse_calls += len(re.findall(r"\.safeParse\(", text))
        if re.search(r"from ['\"]zod['\"]", text):
            files_importing_zod += 1

    largest_files.sort(reverse=True)

    return {
        "oversized_file_counts": oversized_counts,
        "largest_files": [
            {"lines": lines, "path": path} for lines, path in largest_files[:10]
        ],
        "console_calls_in_active_code": console_calls,
        "safeparse_calls": safeparse_calls,
        "files_importing_zod": files_importing_zod,
    }


def collect_repo_identity(repo_root: Path) -> dict[str, Any]:
    return {
        "root": str(repo_root.resolve()),
        "git_sha": git_output(repo_root, ["rev-parse", "HEAD"]),
        "branch": git_output(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"]),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    args = parse_args()
    repo_root = Path(args.repo_root).resolve()
    config_path = (repo_root / args.config).resolve()
    config = read_json(config_path)
    tracked_files = get_tracked_files(repo_root)

    report = {
        "schema_version": config.get("schema_version", 1),
        "repo": collect_repo_identity(repo_root),
        "inventory": collect_inventory(repo_root, tracked_files),
        "legibility": collect_legibility(repo_root, config, tracked_files),
        "enforcement": collect_enforcement(repo_root, config),
        "reliability": collect_reliability(repo_root, config, tracked_files),
        "changeability": collect_changeability(repo_root, config, tracked_files),
    }

    output = json.dumps(report, indent=2 if args.pretty else None, sort_keys=False)
    if args.out:
        output_path = (repo_root / args.out).resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output + "\n")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
