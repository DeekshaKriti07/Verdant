# Submission audit

| Area | Check | Status | Detail |
|---|---|---|---|
| files | AGENTS.md | PASS |  |
| files | code/main.py | PASS |  |
| files | code/README.md | PASS |  |
| files | code/requirements.txt | PASS |  |
| files | code/.env.example | PASS |  |
| files | code/evaluation/evaluation.md | PASS |  |
| files | code/evaluation/usage_report.md | PASS |  |
| files | output.csv | PASS |  |
| files | prompt files | PASS | 8 prompt file(s) under code/prompts (every prompt should be a versioned file) |
| files | log.txt format | PASS | 22 entries, 0 malformed |
| files | log.txt CRLF | PASS |  |
| files | agent-trace export | **BLOCKER** | missing; follow agent_trace_instructions.md, record gaps in log.txt |
| hygiene | .env ignored | PASS |  |
| hygiene | secret scan | PASS | [] |
| output | header/column order | PASS |  |
| output | row count | PASS | 500 rows |
| output | unique ids | PASS |  |
| output | input order preserved | PASS |  |
| output | LF / no BOM | PASS |  |
| output | compact JSON arrays of objects | PASS | 0 bad cells |
| output | budget conservation | PASS | 0 violations |
| output | zero only when confirmed | PASS | [] |
| schema | allocations_json keys vs worked answers | PASS | extra [] |
| schema | decision_metrics_json keys vs worked answers | PASS | extra [] |
| schema | creative_recommendations_json keys vs worked answers | PASS | extra [] |
| schema | comparisons_json keys vs worked answers | PASS | extra ['control_ad_id', 'fits_deadline', 'minimum_observations_per_arm', 'named_element', 'review_reason', 'scope_id'] |
| schema | evidence_refs_json keys vs worked answers | PASS | extra [] |
| tests | pytest | PASS | 35 passed in 13.77s |
| tests | evaluator self-test | PASS | {"clean_errors": [], "detected": 7, "injected": 7, "all_caught": true} |
| tests | judging_fixtures.py | **FAIL** | 1 fail, 4 skipped (live checks) |
| samples | allocations vs worked answers | PASS | 37/37 |
| samples | decision-metric fields | PASS | 2978/2978 |
| samples | evidence-ref recall (mean) | PASS | 0.97 |
| samples | comparison statuses (cases with reference comparisons) | PASS | 7/7 match |
| samples | creative presence | PASS | reference has creative in 7; we match 7; we add creative where reference has none in 0 |
| coverage | test-asking requests with a proposed comparison | WARN | 51/89 (heuristic); missing e.g. ['case_50', 'case_100', 'case_107', 'case_143', 'case_195', 'case_205'] |
| coverage | priced tests carry cost fields | PASS | 0 candidates e.g. [] |
| coverage | deadline tests carry fits_deadline | PASS | 0 candidates e.g. [] |
| quality | creative text repetition | PASS | 47 distinct in 93; top share 4% |
| quality | treatment/creative copies the question (8-word overlap) | PASS | 0 cases e.g. [] |
| quality | generic placeholder treatments | PASS | [] |
| quality | needs_review is informative | PASS | 179/500 rows flagged |
| quality | every row cites evidence | PASS | min 6 refs |
| reports | model calls in usage report | **BLOCKER** | 0 calls; the spec requires the full-run token/cost report, and the model path should be exercised |
| reports | evaluation verdicts | WARN | 0 PASS / 500 WARN / 0 FAIL (all WARN means the judge step has not run) |
| reports | project preflight | PASS | no local artifact errors |
| packaging | code.zip | **BLOCKER** | not built yet (python3 code/tools/package_submission.py) |
| packaging | chat_transcript.zip | **BLOCKER** | not built yet (python3 code/tools/package_submission.py) |
| packaging | agent-trace.zip | **BLOCKER** | not built yet (python3 code/tools/package_submission.py) |

**Totals:** 41 pass, 2 warn, 1 fail, 5 blockers, 0 skipped
**Verdict: NOT READY**

A passing audit is necessary, not sufficient: the operator still reads sample rows, runs the live pass, and signs off.
