"""Regression fixtures for the published Verdant judging contract.

Run: python judging_fixtures.py /path/to/Verdant
Exit 1 indicates at least one unmet expectation.
"""
import argparse
import csv
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile


def read_rows(path, output=False):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if output:
        for row in rows:
            row["unallocated_budget_usd"] = float(row["unallocated_budget_usd"])
            for key in row:
                if key.endswith("_json"):
                    row[key] = json.loads(row[key])
    return rows


def metric(row, ad, scope):
    return next(
        (m for m in row["decision_metrics_json"]
         if (m["ad_variant_id"], m["scope"]["scope_id"]) == (ad, scope)),
        {},
    )


def plan(row):
    return {
        (item["ad_variant_id"], item["scope"]["scope_id"]): item["allocation_usd"]
        for item in row["allocations_json"]
    }


def proposed(row):
    return next((c for c in row["comparisons_json"] if c["status"] == "proposed"), {})


def audit_mutations(root, requests, clean, rows):
    request = requests[clean["case_id"]]
    spec = importlib.util.spec_from_file_location("verdant_evaluator", root / "code/evaluation/accept.py")
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    raw = evaluator.load_raw(root)
    bad_scope = deepcopy(clean)
    bad_scope["allocations_json"][0]["scope"]["scope_id"] = "fixture_foreign_scope"
    fabricated = deepcopy(clean)
    fabricated["evidence_refs_json"].append({"source_id": "fixture_future_report", "detail": "Unverified outcome"})
    causal = deepcopy(clean)
    causal["rationale"] += " The opening alone caused the entire improvement."
    comparison_row = deepcopy(next(row for row in rows if any(
        c['status'] == 'analyzed' and len(c['varied']) > 1 for c in row['comparisons_json']
    )))
    comparison = next(c for c in comparison_row['comparisons_json']
                      if c['status'] == 'analyzed' and len(c['varied']) > 1)
    comparison['finding'] += ' The copy alone caused the improvement.'
    comparison['varied'] = ['copy']
    multivariate_errors, _ = evaluator.audit_case(requests[comparison_row["case_id"]], comparison_row, raw)
    causal_errors, _ = evaluator.audit_case(request, causal, raw)
    print(f"Original causal mutation {clean['case_id']}: {causal_errors}")
    print(f"Masked multivariate mutation {comparison_row['case_id']}: {multivariate_errors}")
    return [
        ("clean evaluator control", not evaluator.audit_case(request, clean, raw)[0]),
        ("foreign scope rejected", any("foreign allocation" in e for e in evaluator.audit_case(request, bad_scope, raw)[0])),
        ("fabricated evidence rejected", any("fixture_future_report" in e for e in evaluator.audit_case(request, fabricated, raw)[0])),
        ("unsupported causal claim rejected", any("unsupported causal claim in rationale" in error for error in causal_errors)
         and any("unsupported causal claim in comparison" in error for error in multivariate_errors)
         and any("disagrees with catalog" in error for error in multivariate_errors)),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    root = parser.parse_args().repo.resolve()
    requests = read_rows(root / "dataset/marketing_requests.csv")
    request_by_id = {row["case_id"]: row for row in requests}
    output = root / "output.csv"
    rows = read_rows(output, output=True)
    by_id = {row["case_id"]: row for row in rows}
    with zipfile.ZipFile(root / "code.zip") as archive:
        latest = json.loads(archive.read("runs/latest.json"))["run_dir"].removeprefix("code/")
        manifest = json.loads(archive.read(f"{latest}/manifest.json"))
        verdicts = json.loads(archive.read(f"{latest}/verdicts.json"))
    expected_ids = [row["case_id"] for row in requests]
    pending = metric(by_id["case_85"], "ad_174", "scope_213").get("secondary", {})
    arms = next(
        (c for c in by_id["case_41"]["comparisons_json"] if c.get("comparison_id") == "ab-test_41"), {}
    )
    checks = [
        ("500 ordered unique outputs", len(by_id) == 500 and [r["case_id"] for r in rows] == expected_ids),
        ("archive manifest and verdicts match CSV", manifest["output_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
         and [v["case_id"] for v in verdicts] == expected_ids),
        ("case_37 rollout caps and balance", plan(by_id["case_37"]) == {("ad_98", "scope_655"): 65, ("ad_98", "scope_656"): 35}
         and by_id["case_37"]["unallocated_budget_usd"] == 30),
        ("case_85 pending secondary stays null and unfunded", pending.get("status") == "pending"
         and pending.get("value") is None and pending.get("meets_limit") is None
         and ("ad_174", "scope_213") not in plan(by_id["case_85"])),
        ("case_41 both recorded arms and the changed element", set(arms.get("arms", [])) == {"arm_01", "arm_02"}
         and arms.get("varied") == ["copy"]),
        ("case_91 test exceeds separate balance", proposed(by_id["case_91"]).get("estimated_cost_usd") == 48
         and proposed(by_id["case_91"]).get("available_for_test_usd") == 27
         and proposed(by_id["case_91"]).get("fits_budget") is False),
        ("case_121 setup fee included", proposed(by_id["case_121"]).get("estimated_cost_usd") == 60
         and proposed(by_id["case_121"]).get("available_for_test_usd") == 62
         and proposed(by_id["case_121"]).get("fits_budget") is True),
        ("case_121 treatment names a size cue", "size" in " ".join(proposed(by_id["case_121"]).get("arms", [])).lower()),
        ("case_36 signed contribution reflected in both metrics",
         metric(by_id["case_36"], "ad_09", "scope_1379").get("primary", {}).get("value") == 4819.36
         and metric(by_id["case_36"], "ad_11", "scope_1379").get("primary", {}).get("value") == 4259.36),
    ]
    checks.extend(audit_mutations(root, request_by_id, by_id["case_37"], rows))
    for name, passed in checks:
        print(f"{'PASS' if passed else 'FAIL'}  {name}")
    print(f"{sum(passed for _, passed in checks)}/{len(checks)} fixture checks passed")
    return 0 if all(passed for _, passed in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
