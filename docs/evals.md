# Evals + quality gates for document agents

`redline eval` scores a document agent against a golden dataset: documents
with known-good expected outcomes. It is the checking layer for agents that
read, summarise, extract from, or act on documents — run it locally, in CI,
or as part of an audit. No document leaves your machine: the harness, the
golden set, and the scoring all run offline.

## Quickstart

```bash
# Score redline-buddy's own deterministic reviewer (regression baseline)
redline eval evals/golden/contract-v1/suite.yaml

# Score another agent's output
redline eval evals/golden/contract-v1/suite.yaml --system outputs.json

# Shareable failure report
redline eval evals/golden/contract-v1/suite.yaml --system outputs.json --format md

# Machine-readable output for dashboards
redline eval evals/golden/contract-v1/suite.yaml --format json

# CI quality gate: fail the build when the score drops
redline eval evals/golden/contract-v1/suite.yaml --fail-below-score 80
redline eval evals/golden/contract-v1/suite.yaml --fail-below-pass-rate 90
```

## How scoring works

Each golden case names a document, a playbook (the job description), and the
expected outcome: the rule ids a correct reviewer must fire, plus the risk
grade those findings imply. Per case the harness computes precision, recall,
and F1 over the rule-id sets (F1 is 1.0 when both sets are empty), exact-match
pass/fail, and grade match. The aggregate is mean F1 (the headline score,
0–100), exact-match pass rate, mean precision/recall, and a per-rule recall
table — the failing set: which rules the system keeps missing, and the worst
cases with their missed and extra findings.

## Scoring your own agent

1. Run your agent over each case document in the suite
   (`evals/golden/contract-v1/cases/*.md`). The playbook for a case tells
   your agent what the job is.
2. Dump one finding list per case as JSON:

```json
{
  "cases": {
    "saas-provider--risky": {
      "findings": [
        {"rule_id": "liability-cap", "severity": "high"},
        {"rule_id": "termination-convenience", "severity": "high"}
      ],
      "grade": "F"
    },
    "saas-vendor--clean": {"findings": []}
  }
}
```

`severity` is optional — when omitted it defaults to the playbook rule's
severity. `grade` is optional too — when omitted it is computed from the
findings' severities. A case missing from the file scores as zero findings
(with a warning). A finding whose rule id is not in the playbook still
counts: the harness scores what the agent claimed.

3. Score it:

```bash
redline eval evals/golden/contract-v1/suite.yaml --system outputs.json --format md
```

## Writing your own suite

A suite is YAML:

```yaml
name: my-suite
version: 1
description: What this suite measures.
task: review
cases:
  - id: vendor-msa-risky
    document: cases/vendor-msa-risky.md
    playbook: saas-vendor        # bundled playbook name, or a path to a YAML file
    expected:
      findings: [liability-cap, indemnity-scope]
      grade: D                   # optional
  - id: vendor-msa-clean
    document: cases/vendor-msa-clean.md
    playbook: saas-vendor
    expected:
      findings: []
      grade: A
```

Document paths are resolved relative to the suite file. `grade` is optional;
when present it must be a letter A–F. Duplicate case ids, missing documents,
and unknown playbooks fail loudly at load time — a suite that loads is a
suite that runs.

## What the builtin baseline means

The contract golden set's expectations were derived from the deterministic
reviewer's own tested behaviour, so `redline eval` with `--system builtin`
scores 100/100. That is expected and stated in the dataset README: it is a
regression baseline, not a capability claim. The honest headline for a new
system is its score relative to that baseline, with the failing set
attached. If the builtin score ever drops below 100, a regression shipped —
treat it like a failing test, because that is what it is.
