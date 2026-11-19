"""Evaluate local retrieval without credentials or external model calls."""

import argparse
import json
from pathlib import Path

from app.retrieval import retrieve


PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CASES = PROJECT_DIR / "evals" / "search-cases.json"


def evaluate(cases_path=DEFAULT_CASES, k=None):
    specification = json.loads(Path(cases_path).read_text(encoding="utf-8"))
    titles = json.loads((PROJECT_DIR / "app" / "catalog.json").read_text(encoding="utf-8"))
    cutoff = k if k is not None else specification.get("k", 3)
    if cutoff < 1:
        raise ValueError("k must be at least 1")
    reports = []
    recalls = []
    for case in specification["cases"]:
        options = dict(case.get("options", {}))
        if options.get("mode") == "semantic":
            raise ValueError("This offline evaluation covers local keyword/theme retrieval only")
        result = retrieve(titles, case["query"], **options)
        records = result["results"]
        all_ids = [record["id"] for record in records]
        top_ids = all_ids[:cutoff]
        expected = set(case.get("expected_ids", []))
        recall = len(expected.intersection(top_ids)) / len(expected) if expected else None
        if recall is not None:
            recalls.append(recall)
        failures = []
        missing = sorted(expected.difference(top_ids))
        if missing:
            failures.append("missing from top results: " + ", ".join(missing))
        forbidden = sorted(set(case.get("excluded_ids", [])).intersection(all_ids))
        if forbidden:
            failures.append("excluded titles returned: " + ", ".join(forbidden))
        if case.get("expected_empty") and records:
            failures.append("expected no matches")
        if len(records) < case.get("minimum_results", 0):
            failures.append("too few results")
        if case.get("first_id") and (not top_ids or top_ids[0] != case["first_id"]):
            failures.append("expected first result: " + case["first_id"])
        expected_type = case.get("expected_type") or options.get("kind")
        if expected_type and any(record["type"] != expected_type for record in records):
            failures.append("type filter was not respected")
        if options.get("genre") and any(options["genre"] not in record["genres"] for record in records):
            failures.append("genre filter was not respected")
        if options.get("available") is not None and any(record["available"] != options["available"] for record in records):
            failures.append("availability filter was not respected")
        reports.append({
            "id": case["id"],
            "query": case["query"],
            "passed": not failures,
            "recall_at_k": recall,
            "top_ids": top_ids,
            "failures": failures,
        })
    return {
        "label": "Local keyword/theme retrieval (not embedding-based semantic search)",
        "k": cutoff,
        "passed": sum(report["passed"] for report in reports),
        "total": len(reports),
        "mean_recall_at_k": sum(recalls) / len(recalls) if recalls else None,
        "cases": reports,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--k", type=int)
    parser.add_argument("--json", action="store_true", help="Print the full evaluation report as JSON")
    arguments = parser.parse_args()
    if arguments.k is not None and arguments.k < 1:
        parser.error("--k must be at least 1")
    report = evaluate(arguments.cases, arguments.k)
    if arguments.json:
        print(json.dumps(report, indent=2))
    else:
        print(report["label"])
        print(f"Cases passed: {report['passed']}/{report['total']}")
        recall = report["mean_recall_at_k"]
        print(f"Mean recall@{report['k']}: {recall:.3f}" if recall is not None else "Mean recall: no expected-title cases")
        for case in report["cases"]:
            status = "PASS" if case["passed"] else "FAIL"
            detail = "; ".join(case["failures"]) if case["failures"] else ", ".join(case["top_ids"]) or "no matches"
            print(f"  {status} {case['id']}: {detail}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
