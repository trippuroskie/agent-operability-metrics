# Agent-Native Metrics

This toolkit provides a config-driven metrics harness for measuring agent
legibility, enforcement, reliability, and changeability over time without
requiring an LLM to infer the current state.

## Files

- `templates/agent-metrics.config.template.json`: Generic starting config for a new repo
- `agent-metrics.config.json`: Example repo-specific metric profile from `bill-splitter`
- `scripts/collect-agent-metrics.py`: Collects a JSON snapshot
- `scripts/compare-agent-metrics.py`: Compares two snapshots and reports deltas
- `metrics/current.json`: Example snapshot from `bill-splitter`

## Core Metric Groups

### Legibility

- `authoritative_surface_ratio`: Share of tracked files that live in known active roots
- `search_noise_ratio`: Share of tracked files that live in non-authoritative or noisy roots
- `duplicate_source_pairs.count`: Count of logical modules that exist in both TypeScript and JavaScript forms
- `required_docs.present_count`: How many canonical docs exist
- `boundary_purity_violations.total`: Count of known structural smells
- `documentation_drift.total_matches`: Count of stale-doc matches using configured drift checks

### Enforcement

- `packages_with_build_script`
- `packages_with_lint_script`
- `packages_with_test_script`
- `package_script_counts`
- `enforcement_glob_counts`

### Reliability

- `command_truthfulness_score`: Share of canonical commands that exit successfully
- `truth_commands`: Exit code, timeout, duration, and output preview for each canonical command
- `test_file_counts`: Test file counts by area

### Changeability

- `oversized_file_counts`
- `largest_files`
- `console_calls_in_active_code`
- `safeparse_calls`
- `files_importing_zod`

## Commands

Collect a pretty JSON snapshot for a repo that already has a config:

```bash
python3 scripts/collect-agent-metrics.py --config agent-metrics.config.json --pretty
```

Write a snapshot to disk:

```bash
python3 scripts/collect-agent-metrics.py \
  --config agent-metrics.config.json \
  --pretty \
  --out metrics/current.json
```

Compare two snapshots:

```bash
python3 scripts/compare-agent-metrics.py \
  --before metrics/before.json \
  --after metrics/current.json \
  --pretty
```

Write a delta report:

```bash
python3 scripts/compare-agent-metrics.py \
  --before metrics/before.json \
  --after metrics/current.json \
  --pretty \
  --out metrics/delta.json
```

## Use With A New Codebase

Start from the template:

```bash
cp templates/agent-metrics.config.template.json /path/to/target-repo/agent-metrics.config.json
```

Then customize the config for the target repo:

1. Set `authoritative_roots`
2. Set `active_code_roots`
3. Set `noise_globs`
4. Add `required_docs`
5. Add `truth_commands`
6. Add repo-specific `boundary_violation_globs`
7. Add repo-specific `doc_drift_checks`

Run the collector from this toolkit against the target repo:

```bash
python3 scripts/collect-agent-metrics.py \
  --repo-root /path/to/target-repo \
  --config /path/to/target-repo/agent-metrics.config.json \
  --pretty \
  --out /path/to/target-repo/metrics/current.json
```

The output schema is stable enough to ingest into another app or dashboard.
