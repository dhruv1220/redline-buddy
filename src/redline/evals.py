"""Eval harness: score document-agent output against golden datasets.

A suite is YAML (see ``evals/golden/contract-v1/suite.yaml``)::

    name: contract-v1
    version: 1
    description: ...
    task: review
    cases:
      - id: saas-provider--risky
        document: cases/saas-provider--risky.md
        playbook: saas-provider
        expected:
          findings: [liability-cap, termination-convenience]
          grade: F

A case names a document, the playbook that defines the job, and the expected
outcome: the rule ids a correct reviewer must fire, plus the risk grade those
findings imply. The harness scores two kinds of system under test:

- ``builtin`` — redline-buddy's own deterministic reviewer, run on each case
  document. This is the regression baseline: the golden expectations were
  derived from the reviewer's own tested behaviour, so a builtin score of
  100% is expected. Its value is catching regressions, not proving capability.
- An external JSON file — any document agent's output, as
  ``{"cases": {<case-id>: {"findings": [{"rule_id", "severity"}], "grade": ...}}}``.
  This is the audit path: a team runs their agent over the golden documents,
  dumps one finding list per case, and the harness scores it. The harness is
  local-first — a team can run it themselves and no document leaves their
  machine.

Per case the harness reports precision / recall / F1 over the rule-id sets
(F1 is 1.0 when both sets are empty), exact-match pass/fail, and grade match.
The aggregate adds pass rate, mean F1, and a per-rule recall table — the
failing set: which rules the system under test keeps missing.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .ingest import IngestionError, extract_text
from .playbook import PlaybookError, bundled_playbook_path, load_playbook
from .review import Finding, review_contract
from .score import risk_grade, risk_score


class EvalError(ValueError):
    """A suite, system file, or case is malformed or unresolvable."""


@dataclass
class EvalCase:
    id: str
    document: Path  # resolved against the suite file's directory
    playbook_name: str  # bundled playbook name, or a path (see load_suite)
    playbook_path: Path | None  # resolved path when playbook is a file
    expected_findings: frozenset[str]
    expected_grade: str | None


@dataclass
class Suite:
    name: str
    version: int
    description: str
    task: str
    cases: list[EvalCase]
    source: Path


@dataclass
class CaseResult:
    case_id: str
    expected: frozenset[str]
    actual: frozenset[str]
    precision: float
    recall: float
    f1: float
    exact: bool
    expected_grade: str | None
    actual_grade: str | None
    grade_match: bool | None
    missed: list[str]
    extra: list[str]


@dataclass
class SuiteResult:
    suite_name: str
    suite_version: int
    system: str
    results: list[CaseResult]
    pass_rate: float
    mean_f1: float
    mean_precision: float
    mean_recall: float
    grade_match_rate: float | None
    # rule_id -> {"expected": n, "found": n, "recall": float}
    per_rule: dict[str, dict[str, float | int]]
    warnings: list[str] = field(default_factory=list)

    @property
    def score_pct(self) -> float:
        """Headline score for CI gates: mean F1 as a 0–100 percentage."""
        return round(self.mean_f1 * 100, 1)


def _req(mapping: dict, key: str, where: str):
    if key not in mapping:
        raise EvalError(f"{where}: missing required key {key!r}")
    return mapping[key]


def _resolve_playbook(name_or_path: str, suite_dir: Path) -> tuple[str, Path | None]:
    """Resolve a playbook reference: bundled name, or a path relative to the suite.

    Returns ``(display_name, file_path_or_None)``; file_path is None only for
    bundled playbooks, whose path is resolved by the playbook module.
    """
    p = Path(name_or_path)
    if p.is_file():
        return name_or_path, p
    candidate = suite_dir / name_or_path
    if candidate.is_file():
        return name_or_path, candidate
    bundled = bundled_playbook_path(name_or_path)
    if bundled.is_file():
        return name_or_path, None
    raise EvalError(f"playbook not found: {name_or_path!r} (not a file, not bundled)")


def load_suite(path: str | Path) -> Suite:
    """Load and validate an eval suite YAML file."""
    p = Path(path)
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise EvalError(f"suite not found: {p}")
    except yaml.YAMLError as exc:
        raise EvalError(f"suite is not valid YAML: {p}: {exc}")
    if not isinstance(data, dict):
        raise EvalError(f"suite must be a YAML mapping: {p}")
    cases_raw = _req(data, "cases", str(p))
    if not isinstance(cases_raw, list) or not cases_raw:
        raise EvalError(f"{p}: 'cases' must be a non-empty list")

    suite_dir = p.resolve().parent
    cases: list[EvalCase] = []
    seen: set[str] = set()
    for i, raw in enumerate(cases_raw):
        where = f"{p} case #{i}"
        if not isinstance(raw, dict):
            raise EvalError(f"{where}: case must be a mapping")
        case_id = str(_req(raw, "id", where))
        if case_id in seen:
            raise EvalError(f"{where}: duplicate case id {case_id!r}")
        seen.add(case_id)
        doc = suite_dir / str(_req(raw, "document", where))
        if not doc.is_file():
            raise EvalError(f"{where}: document not found: {doc}")
        playbook_ref = str(_req(raw, "playbook", where))
        _, playbook_path = _resolve_playbook(playbook_ref, suite_dir)
        expected_raw = _req(raw, "expected", where)
        if not isinstance(expected_raw, dict):
            raise EvalError(f"{where}: 'expected' must be a mapping")
        findings = expected_raw.get("findings", [])
        if not isinstance(findings, list):
            raise EvalError(f"{where}: 'expected.findings' must be a list")
        grade = expected_raw.get("grade")
        if grade is not None and str(grade) not in ("A", "B", "C", "D", "F"):
            raise EvalError(f"{where}: 'expected.grade' must be a letter A–F")
        cases.append(
            EvalCase(
                id=case_id,
                document=doc,
                playbook_name=playbook_ref,
                playbook_path=playbook_path,
                expected_findings=frozenset(str(x) for x in findings),
                expected_grade=str(grade) if grade is not None else None,
            )
        )
    return Suite(
        name=str(_req(data, "name", str(p))),
        version=int(data.get("version", 1)),
        description=str(data.get("description", "")),
        task=str(data.get("task", "review")),
        cases=cases,
        source=p,
    )


def _prf(expected: frozenset[str], actual: frozenset[str]) -> tuple[float, float, float]:
    """Precision / recall / F1 over two rule-id sets, with empty-set handling.

    Both empty is a perfect score. An empty expected set with actual findings
    scores precision 0 (false alarms) and recall 1 (nothing to miss); an empty
    actual set against a non-empty expected set scores precision 0, recall 0.
    """
    tp = len(expected & actual)
    if not expected and not actual:
        return 1.0, 1.0, 1.0
    precision = tp / len(actual) if actual else 0.0
    recall = tp / len(expected) if expected else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def _score_case(
    case: EvalCase,
    actual_findings: list[Finding],
    *,
    actual_grade: str | None = None,
) -> CaseResult:
    actual_ids = frozenset(f.rule_id for f in actual_findings)
    precision, recall, f1 = _prf(case.expected_findings, actual_ids)
    grade = actual_grade if actual_grade is not None else risk_grade(risk_score(actual_findings))
    grade_match = None
    if case.expected_grade is not None:
        grade_match = grade == case.expected_grade
    return CaseResult(
        case_id=case.id,
        expected=case.expected_findings,
        actual=actual_ids,
        precision=precision,
        recall=recall,
        f1=f1,
        exact=actual_ids == case.expected_findings,
        expected_grade=case.expected_grade,
        actual_grade=grade,
        grade_match=grade_match,
        missed=sorted(case.expected_findings - actual_ids),
        extra=sorted(actual_ids - case.expected_findings),
    )


def _load_case_playbook(case: EvalCase):
    try:
        if case.playbook_path is not None:
            return load_playbook(case.playbook_path)
        return load_playbook(bundled_playbook_path(case.playbook_name))
    except PlaybookError as exc:
        raise EvalError(f"case {case.id!r}: {exc}")


def run_builtin(suite: Suite, *, ocr: bool = False) -> SuiteResult:
    """Score redline-buddy's own deterministic reviewer on every suite case."""
    results: list[CaseResult] = []
    for case in suite.cases:
        playbook = _load_case_playbook(case)
        try:
            text = extract_text(case.document, ocr=ocr)
        except IngestionError as exc:
            raise EvalError(f"case {case.id!r}: cannot read document: {exc}")
        results.append(_score_case(case, review_contract(text, playbook)))
    return _aggregate(suite, "builtin", results)


def _external_case_output(data: dict) -> dict[str, dict]:
    """Normalize external system output to {case_id: {findings, grade}}.

    Accepts either ``{"cases": {...}}`` or a bare ``{case_id: {...}}`` mapping.
    """
    if not isinstance(data, dict):
        raise EvalError("external system output must be a JSON object")
    cases = data.get("cases", data)
    if not isinstance(cases, dict):
        raise EvalError("external system output: 'cases' must be an object")
    return cases


def run_external(suite: Suite, system_path: str | Path) -> SuiteResult:
    """Score an external agent's output (JSON) against the suite.

    The file maps each case id to that agent's findings for the case document:
    ``{"cases": {<id>: {"findings": [{"rule_id", "severity"}], "grade": "C"}}}``.
    A case missing from the file scores as zero findings (a warning is added);
    a finding whose rule id is not in the case playbook still counts — the
    harness scores what the agent claimed, it does not grade the claim.
    Severity defaults to the playbook rule's severity when the agent omits it.
    """
    p = Path(system_path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise EvalError(f"system output not found: {p}")
    except json.JSONDecodeError as exc:
        raise EvalError(f"system output is not valid JSON: {p}: {exc}")
    outputs = _external_case_output(data)
    results: list[CaseResult] = []
    warnings: list[str] = []
    for case in suite.cases:
        playbook = _load_case_playbook(case)
        severities = {r.id: r.severity for r in playbook.rules}
        entry = outputs.get(case.id)
        if entry is None:
            warnings.append(f"case {case.id!r}: no output from system; scored as no findings")
            findings: list[Finding] = []
            grade = None
        else:
            if not isinstance(entry, dict):
                raise EvalError(f"system output for case {case.id!r} must be an object")
            raw = entry.get("findings", [])
            if not isinstance(raw, list):
                raise EvalError(f"system output for case {case.id!r}: 'findings' must be a list")
            findings = []
            for f in raw:
                if not isinstance(f, dict) or "rule_id" not in f:
                    raise EvalError(
                        f"system output for case {case.id!r}: each finding needs 'rule_id'"
                    )
                rid = str(f["rule_id"])
                findings.append(
                    Finding(
                        rule_id=rid,
                        title="",
                        severity=str(f.get("severity") or severities.get(rid, "medium")),
                        excerpt="",
                        why="",
                        suggestion="",
                    )
                )
            grade = entry.get("grade")
            if grade is not None and str(grade) not in ("A", "B", "C", "D", "F"):
                raise EvalError(f"system output for case {case.id!r}: 'grade' must be A–F")
            grade = str(grade) if grade is not None else None
        results.append(_score_case(case, findings, actual_grade=grade))
    return _aggregate(suite, str(p), results, warnings=warnings)


def _aggregate(
    suite: Suite, system: str, results: list[CaseResult], *, warnings: list[str] | None = None
) -> SuiteResult:
    n = len(results)
    passes = sum(1 for r in results if r.exact)
    graded = [r for r in results if r.grade_match is not None]
    per_rule: dict[str, dict[str, float | int]] = {}
    for r in results:
        for rid in r.expected:
            entry = per_rule.setdefault(rid, {"expected": 0, "found": 0, "recall": 0.0})
            entry["expected"] = int(entry["expected"]) + 1
            if rid in r.actual:
                entry["found"] = int(entry["found"]) + 1
    for entry in per_rule.values():
        exp = int(entry["expected"])
        entry["recall"] = round(int(entry["found"]) / exp, 3) if exp else 1.0
    return SuiteResult(
        suite_name=suite.name,
        suite_version=suite.version,
        system=system,
        results=results,
        pass_rate=round(passes / n, 3) if n else 0.0,
        mean_f1=round(sum(r.f1 for r in results) / n, 3) if n else 0.0,
        mean_precision=round(sum(r.precision for r in results) / n, 3) if n else 0.0,
        mean_recall=round(sum(r.recall for r in results) / n, 3) if n else 0.0,
        grade_match_rate=(
            round(sum(1 for r in graded if r.grade_match) / len(graded), 3) if graded else None
        ),
        per_rule=per_rule,
        warnings=warnings or [],
    )


def result_to_dict(result: SuiteResult) -> dict:
    """Machine-readable form of a suite result (``--format json``)."""
    return {
        "suite": result.suite_name,
        "suite_version": result.suite_version,
        "system": result.system,
        "score_pct": result.score_pct,
        "pass_rate": result.pass_rate,
        "mean_f1": result.mean_f1,
        "mean_precision": result.mean_precision,
        "mean_recall": result.mean_recall,
        "grade_match_rate": result.grade_match_rate,
        "cases": [
            {
                "id": r.case_id,
                "f1": round(r.f1, 3),
                "precision": round(r.precision, 3),
                "recall": round(r.recall, 3),
                "exact": r.exact,
                "expected_grade": r.expected_grade,
                "actual_grade": r.actual_grade,
                "grade_match": r.grade_match,
                "missed": r.missed,
                "extra": r.extra,
            }
            for r in result.results
        ],
        "per_rule": result.per_rule,
        "warnings": result.warnings,
    }


def render_text(result: SuiteResult) -> str:
    lines = [
        f"eval: {result.suite_name} v{result.suite_version} — system: {result.system}",
        f"score: {result.score_pct}/100 (mean F1) · pass rate: {result.pass_rate:.0%} "
        f"({sum(1 for r in result.results if r.exact)}/{len(result.results)} exact) · "
        f"mean precision {result.mean_precision:.2f} · mean recall {result.mean_recall:.2f}",
    ]
    if result.grade_match_rate is not None:
        lines.append(f"grade match: {result.grade_match_rate:.0%}")
    for w in result.warnings:
        lines.append(f"warning: {w}")
    worst = sorted(result.results, key=lambda r: (r.f1, r.case_id))[:10]
    lines.append("")
    lines.append("worst cases (lowest F1):")
    for r in worst:
        detail = []
        if r.missed:
            detail.append(f"missed: {', '.join(r.missed)}")
        if r.extra:
            detail.append(f"extra: {', '.join(r.extra)}")
        lines.append(f"  {r.case_id}: F1 {r.f1:.2f} — {'; '.join(detail) or 'exact'}")
    return "\n".join(lines)


def render_markdown(result: SuiteResult) -> str:
    """Shareable failure report: headline scores plus the failing set."""
    lines = [
        f"# Eval report: {result.suite_name} v{result.suite_version}",
        "",
        f"System under test: `{result.system}`",
        "",
        f"- **Score: {result.score_pct}/100** (mean F1)",
        f"- Pass rate (exact match): **{result.pass_rate:.0%}** "
        f"({sum(1 for r in result.results if r.exact)}/{len(result.results)})",
        f"- Mean precision {result.mean_precision:.2f} · mean recall {result.mean_recall:.2f}",
    ]
    if result.grade_match_rate is not None:
        lines.append(f"- Grade match: {result.grade_match_rate:.0%}")
    for w in result.warnings:
        lines.append(f"- ⚠️ {w}")
    lines += ["", "## Failing set — worst cases", ""]
    worst = sorted(result.results, key=lambda r: (r.f1, r.case_id))
    lines.append("| case | F1 | missed (expected, not found) | extra (found, not expected) |")
    lines.append("|---|---|---|---|")
    for r in worst:
        if r.exact:
            continue
        lines.append(
            f"| {r.case_id} | {r.f1:.2f} | {', '.join(r.missed) or '—'} | "
            f"{', '.join(r.extra) or '—'} |"
        )
    weak = sorted(
        ((rid, e) for rid, e in result.per_rule.items() if float(e["recall"]) < 1.0),
        key=lambda kv: (float(kv[1]["recall"]), kv[0]),
    )
    lines += ["", "## Per-rule recall (rules the system keeps missing)", ""]
    if not weak:
        lines.append("No rule was ever missed.")
    else:
        lines.append("| rule | expected (cases) | found | recall |")
        lines.append("|---|---|---|---|")
        for rid, e in weak:
            lines.append(f"| {rid} | {e['expected']} | {e['found']} | {float(e['recall']):.0%} |")
    return "\n".join(lines) + "\n"
