# AGENTS

Use this repository as a toolkit for collecting and comparing agent-operability metrics on other codebases.

## Start Here

- Read `README.md` for the overall workflow
- Read `docs/references/agent-native-metrics.md` for metric definitions
- Use `templates/agent-metrics.config.template.json` as the starting point for a new repo

## Sources Of Truth

- `scripts/collect-agent-metrics.py`: Canonical collector
- `scripts/compare-agent-metrics.py`: Canonical comparator
- `templates/agent-metrics.config.template.json`: Canonical template for new repos
- `agent-metrics.config.json`: Example config from `bill-splitter`
- `metrics/current.json`: Example snapshot output from `bill-splitter`

## Agent Workflow

1. Ask which target repo should be measured
2. Create or update a repo-local `agent-metrics.config.json`
3. Prefer explicit, repo-specific authoritative roots and noise globs
4. Run the collector and store a baseline snapshot
5. Run the compare script for before/after measurements
6. Do not infer metrics that the collector can measure directly

## Guardrails

- Prefer mechanical checks over prose
- Keep configs repo-specific; do not force a generic monorepo shape onto every repo
- Treat `agent-metrics.config.json` and `metrics/current.json` in this repo as examples, not defaults
- If a metric matters repeatedly, add it to config-driven collection rather than documenting it only in markdown
