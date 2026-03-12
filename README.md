# Agent Operability Metrics

`agent-operability-metrics` is a small, config-driven toolkit for measuring how
agent-friendly a codebase is without relying on an LLM to infer the result.

It is designed to answer questions like:

- How much of this repo is clearly authoritative vs noisy or ambiguous?
- How many duplicate source-of-truth files exist?
- How truthful are the documented validation commands?
- How much mechanical enforcement exists today?
- Is the repo getting more or less agent-operable over time?

The collector emits stable JSON snapshots that can be:

- committed into a repo
- stored as CI artifacts
- compared across commits or PRs
- ingested into a separate dashboard or migration app

## What Is Included

- `scripts/collect-agent-metrics.py`: Collect a machine-readable snapshot
- `scripts/compare-agent-metrics.py`: Compare two snapshots and compute deltas
- `templates/agent-metrics.config.template.json`: Generic starting config for a new repo
- `agent-metrics.config.json`: Example repo-specific config from the original `bill-splitter` migration
- `metrics/current.json`: Example snapshot generated from the original `bill-splitter` repo
- `docs/references/agent-native-metrics.md`: Metric definitions and command reference
- `AGENTS.md`: Short operating guide for agents using this toolkit

## Design Goals

- Mechanical and repeatable over inferential
- Repo-local configuration over hard-coded assumptions
- Cheap to run in CI and local workflows
- Portable across monorepos and single-app repos
- Useful both during migration and for long-term repo maintenance

## Quick Start

### Option 1: Copy Into A Target Repo

This is the simplest workflow when you want the metrics to live with the codebase.

1. Copy `scripts/collect-agent-metrics.py`
2. Copy `scripts/compare-agent-metrics.py`
3. Copy `templates/agent-metrics.config.template.json` into the target repo as `agent-metrics.config.json`
4. Customize the config for the target repo
5. Run the collector from the target repo

Example:

```bash
cp /path/to/agent-operability-metrics/scripts/*.py /path/to/target-repo/scripts/
cp /path/to/agent-operability-metrics/templates/agent-metrics.config.template.json /path/to/target-repo/agent-metrics.config.json

cd /path/to/target-repo
python3 scripts/collect-agent-metrics.py --config agent-metrics.config.json --pretty --out metrics/current.json
```

### Option 2: Run The Toolkit Against Another Repo

You can also keep this toolkit in its own repository and point it at any target codebase.

Example:

```bash
python3 /path/to/agent-operability-metrics/scripts/collect-agent-metrics.py \
  --repo-root /path/to/target-repo \
  --config /path/to/target-repo/agent-metrics.config.json \
  --pretty \
  --out /path/to/target-repo/metrics/current.json
```

Compare snapshots:

```bash
python3 /path/to/agent-operability-metrics/scripts/compare-agent-metrics.py \
  --before /path/to/target-repo/metrics/before.json \
  --after /path/to/target-repo/metrics/current.json \
  --pretty \
  --out /path/to/target-repo/metrics/delta.json
```

## Workflow For A New Codebase

1. Start with `templates/agent-metrics.config.template.json`
2. Define authoritative roots
3. Define active code roots
4. Define known noise globs
5. Define required docs and canonical validation commands
6. Add repo-specific boundary and doc-drift checks
7. Generate an initial baseline snapshot
8. Re-run snapshots before and after each migration phase

## How To Customize The Config

The config drives the collector. The most important fields are:

- `authoritative_roots`: Directories agents should treat as the primary source of truth
- `active_code_roots`: Paths used for metrics like logging count and schema usage
- `noise_globs`: Non-authoritative or search-noisy tracked files
- `duplicate_source_roots`: Roots where duplicate `.js` and `.ts/.tsx` pairs should be detected
- `required_docs`: Files that should exist in an agent-native repo
- `package_manifests`: Package manifests used for script coverage metrics
- `enforcement_globs`: Mechanically enforced repo surfaces such as CI workflows
- `truth_commands`: Canonical commands to run and verify
- `test_globs`: Test-file globs by area
- `boundary_violation_globs`: Known structural smell checks
- `doc_drift_checks`: Regex-like content checks for stale or misleading documentation

## Recommended Baseline Metrics

If you only track a short list, start with:

- `authoritative_surface_ratio`
- `search_noise_ratio`
- `duplicate_source_pairs.count`
- `required_docs.present_count`
- `boundary_purity_violations.total`
- `documentation_drift.total_matches`
- `command_truthfulness_score`
- `test_file_counts`
- `oversized_file_counts`

## Output Model

Each snapshot contains:

- `repo`: identity and timestamp
- `inventory`: high-level file counts
- `legibility`: ambiguity and trust signals
- `enforcement`: script and CI-style enforcement signals
- `reliability`: command truthfulness and test surface counts
- `changeability`: large-file and code-shape signals

The schema is intentionally plain JSON so another app can ingest it without repo-specific parsing logic.

## Example Artifacts In This Repo

- `agent-metrics.config.json` is an example config from `bill-splitter`
- `metrics/current.json` is an example snapshot from that repo

Treat those as examples, not universal defaults.

## Validation

The scripts only require Python 3 and Git. They do not require external Python packages.

Basic sanity check:

```bash
python3 scripts/compare-agent-metrics.py --before metrics/current.json --after metrics/current.json --pretty
```

## Next Improvements

- Add a score calculator that rolls metrics into explicit `ambiguity` and `trust` subscores
- Add a markdown report generator from snapshot JSON
- Add CI examples for automatically publishing snapshots as artifacts
