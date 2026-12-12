"""Tests for the eval harness (redline eval)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from redline.evals import (
    EvalError,
    _prf,
    load_suite,
    render_markdown,
    result_to_dict,
    run_builtin,
    run_external,
)

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
GOLDEN = ROOT / "evals" / "golden" / "contract-v1" / "suite.yaml"

PLAYBOOK_YAML = """\
name: mini-msa
version: 1
description: Two-rule playbook for eval tests.
rules:
  - id: unlimited-liability
    title: Unlimited liability
    severity: high
    description: d
    why: w
    suggestion: s
    check:
      kind: forbids_any
      patterns: ["unlimited liability"]
  - id: missing-governing-law
    title: No governing law
    severity: medium
    description: d
    why: w
    suggestion: s
    check:
      kind: requires_any
      patterns: ["governing law"]
"""

RISKY_DOC = "This agreement imposes unlimited liability on the vendor."
CLEAN_DOC = "This agreement is governed by governing law of California."


def _mini_suite(tmp_path: Path) -> Path:
    (tmp_path / "mini.yaml").write_text(
        "name: mini\nversion: 1\ndescription: test suite\ntask: review\n", encoding="utf-8"
    )
    (tmp_path / "mini-playbook.yaml").write_text(PLAYBOOK_YAML, encoding="utf-8")
    (tmp_path / "risky.md").write_text(RISKY_DOC, encoding="utf-8")
    (tmp_path / "clean.md").write_text(CLEAN_DOC, encoding="utf-8")
    suite = {
        "name": "mini",
        "version": 1,
        "description": "test suite",
        "task": "review",
        "cases": [
            {
                "id": "risky",
                "document": "risky.md",
                "playbook": "mini-playbook.yaml",
                # high (15) + medium (7) = 22 -> score 78 -> grade B
                "expected": {"findings": ["unlimited-liability", "missing-governing-law"], "grade": "B"},
            },
            {
                "id": "clean",
                "document": "clean.md",
                "playbook": "mini-playbook.yaml",
                "expected": {"findings": [], "grade": "A"},
            },
        ],
    }
    path = tmp_path / "suite.yaml"
    path.write_text(yaml.safe_dump(suite), encoding="utf-8")
    return path


def test_prf_edge_cases():
    assert _prf(frozenset(), frozenset()) == (1.0, 1.0, 1.0)
    p, r, f = _prf(frozenset(), frozenset({"x"}))
    assert p == 0.0 and r == 1.0 and f == 0.0
    p, r, f = _prf(frozenset({"x", "y"}), frozenset())
    assert p == 0.0 and r == 0.0 and f == 0.0
    p, r, f = _prf(frozenset({"a", "b"}), frozenset({"a", "c"}))
    assert p == 0.5 and r == 0.5 and f == 0.5


def test_load_suite_rejects_bad_input(tmp_path):
    base = _mini_suite(tmp_path)
    data = yaml.safe_load(base.read_text(encoding="utf-8"))
    # duplicate case id
    data["cases"].append(dict(data["cases"][0]))
    bad = tmp_path / "dup.yaml"
    bad.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(EvalError, match="duplicate case id"):
        load_suite(bad)
    # missing document
    data["cases"][0]["document"] = "nope.md"
    bad.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(EvalError, match="document not found"):
        load_suite(bad)
    # unknown playbook
    data["cases"][0]["document"] = "risky.md"
    data["cases"][0]["playbook"] = "no-such-playbook"
    bad.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(EvalError, match="playbook not found"):
        load_suite(bad)
    # bad grade
    data["cases"][0]["playbook"] = "mini-playbook.yaml"
    data["cases"][0]["expected"]["grade"] = "Z"
    bad.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(EvalError, match="grade"):
        load_suite(bad)
    # missing file
    with pytest.raises(EvalError, match="suite not found"):
        load_suite(tmp_path / "missing.yaml")


def test_run_builtin_mini_suite(tmp_path):
    suite = load_suite(_mini_suite(tmp_path))
    result = run_builtin(suite)
    assert result.score_pct == 100.0
    assert result.pass_rate == 1.0
    assert result.grade_match_rate == 1.0
    assert {r.case_id for r in result.results} == {"risky", "clean"}


def test_run_external_perfect_and_partial(tmp_path):
    suite = load_suite(_mini_suite(tmp_path))
    perfect = {
        "cases": {
            "risky": {
                "findings": [
                    {"rule_id": "unlimited-liability", "severity": "high"},
                    {"rule_id": "missing-governing-law", "severity": "medium"},
                ],
                "grade": "B",
            },
            "clean": {"findings": []},
        }
    }
    path = tmp_path / "perfect.json"
    path.write_text(json.dumps(perfect), encoding="utf-8")
    result = run_external(suite, path)
    assert result.score_pct == 100.0
    assert result.pass_rate == 1.0

    partial = {
        "cases": {
            "risky": {"findings": [{"rule_id": "unlimited-liability"}]},
            "clean": {"findings": [{"rule_id": "bogus", "severity": "high"}]},
        }
    }
    path.write_text(json.dumps(partial), encoding="utf-8")
    result = run_external(suite, path)
    assert result.score_pct < 100.0
    assert result.pass_rate == 0.0
    by_id = {r.case_id: r for r in result.results}
    assert by_id["risky"].missed == ["missing-governing-law"]
    assert by_id["risky"].f1 == pytest.approx(2 / 3, abs=0.01)
    assert by_id["clean"].extra == ["bogus"]
    assert by_id["clean"].f1 == 0.0
    # severity defaults to the playbook rule's severity when omitted
    assert by_id["risky"].actual_grade is not None


def test_run_external_missing_case_warns(tmp_path):
    suite = load_suite(_mini_suite(tmp_path))
    path = tmp_path / "partial.json"
    path.write_text(json.dumps({"cases": {"clean": {"findings": []}}}), encoding="utf-8")
    result = run_external(suite, path)
    assert len(result.warnings) == 1
    assert "risky" in result.warnings[0]
    by_id = {r.case_id: r for r in result.results}
    assert by_id["risky"].f1 == 0.0


def test_run_external_rejects_bad_input(tmp_path):
    suite = load_suite(_mini_suite(tmp_path))
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(EvalError, match="not valid JSON"):
        run_external(suite, path)
    path.write_text(json.dumps({"cases": {"risky": {"findings": [{"severity": "high"}]}}}), encoding="utf-8")
    with pytest.raises(EvalError, match="rule_id"):
        run_external(suite, path)
    with pytest.raises(EvalError, match="not found"):
        run_external(suite, tmp_path / "missing.json")


def test_golden_suite_self_consistency():
    """The checked-in golden set scores 100/100 on the builtin reviewer.

    This is the regression baseline: expectations were derived from the
    reviewer's own tested behaviour, so anything below 100 means a
    regression shipped (or the dataset drifted from the tests).
    """
    suite = load_suite(GOLDEN)
    assert len(suite.cases) == 84
    result = run_builtin(suite)
    assert result.score_pct == 100.0
    assert result.pass_rate == 1.0
    assert result.grade_match_rate == 1.0
    assert not result.warnings


def test_build_golden_check_passes():
    proc = subprocess.run(
        [sys.executable, "scripts/build_golden.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    assert "84 cases" in proc.stdout


def test_render_markdown_lists_failing_set(tmp_path):
    suite = load_suite(_mini_suite(tmp_path))
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps({"cases": {"risky": {"findings": []}, "clean": {"findings": []}}}),
        encoding="utf-8",
    )
    result = run_external(suite, path)
    md = render_markdown(result)
    assert "missing-governing-law" in md
    assert "unlimited-liability" in md
    assert "per-rule recall" in md.lower()


def _cli(*argv: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=str(SRC))
    return subprocess.run(
        [sys.executable, "-m", "redline.cli", *argv],
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


def test_cli_eval_builtin_and_gates(tmp_path):
    proc = _cli("eval", str(GOLDEN))
    assert proc.returncode == 0, proc.stderr
    assert "100.0/100" in proc.stdout
    # gate passes at exactly the score, fails above it
    assert _cli("eval", str(GOLDEN), "--fail-below-score", "100").returncode == 0
    assert _cli("eval", str(GOLDEN), "--fail-below-score", "101").returncode == 1
    assert _cli("eval", str(GOLDEN), "--fail-below-pass-rate", "101").returncode == 1
    # bad suite path is a usage error
    assert _cli("eval", str(tmp_path / "nope.yaml")).returncode == 2
    # json output parses and carries the headline numbers
    proc = _cli("eval", str(GOLDEN), "--format", "json")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["score_pct"] == 100.0
    assert data["pass_rate"] == 1.0
    assert len(data["cases"]) == 84


def test_cli_eval_external(tmp_path):
    suite = load_suite(_mini_suite(tmp_path))
    out = tmp_path / "out.json"
    out.write_text(
        json.dumps({"cases": {"risky": {"findings": []}, "clean": {"findings": []}}}),
        encoding="utf-8",
    )
    proc = _cli("eval", str(tmp_path / "suite.yaml"), "--system", str(out))
    assert proc.returncode == 0, proc.stderr
    # risky case scores 0, clean case scores 100 -> mean F1 50.0
    assert "50.0/100" in proc.stdout
