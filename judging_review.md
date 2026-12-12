# VERDANT submission review

**Readiness verdict: draft.** The scorer produced 500 unique, ordered plans and the archived evaluator reported 0 hard failures and 500 warnings. The targeted fixtures below passed 10 of 13 checks. This is a local review against the repository rubric. HackerRank's official score is unavailable.

Reviewed run: `20261212T180846Z-0b5b2528`. CSV SHA-256: `18cc0dc972ddceedec3084cfc8a8213cbca371cfee3f596899b895366a3319c2`.

| Published criterion | Local assessment | Evidence |
|---|---|---|
| Evidence | Strong for structured records | Archived audit checks native references, scope, and publication cutoffs. The run retrieved a brief for all 500 cases. The brief's presence does not establish that all its contract terms were applied. |
| Reasoning | Partial | Case 41 reports both recorded arms and identifies copy as the changed element. Case 121 adds both arms and the setup fee correctly, but the treatment omits the requested size cue. Media decoding establishes file and timestamp provenance. Its semantic relevance still needs evaluation. |
| Decision | Partial | Case 37 allocates $65 and $35, leaving $30. Case 85 leaves the pending ad unfunded and preserves nulls. Case 36 leaves $125 unallocated because it misses both signed per-ad contribution terms. |
| Evaluator | Partial | One verdict per case and coverage of structural, numeric, and scope checks. A seeded causal claim in the rationale passed the current evaluator. |
| Usage and cost | Present for this run | The archived report reconciles to the CSV hash and ledger. The scored run made zero model calls. |
| Submission artifacts | Incomplete | The code archive and CSV match. The transcript ZIP is missing the raw hosted coding-session export. |

## Findings from the original draft

| Fixture | Expected | Observed | Fix |
|---|---|---|---|
| Case 36, signed contribution | Apply the terms effective before the cutoff. Historical net value is 280 × $22 − $1,340.64 = $4,819.36 for ad_09 and 224 × $25 − $1,340.64 = $4,259.36 for ad_11. | Both primary values are null. The solver retains the full $125. | Extract dated per-ad terms with source quotes, validate applicability before the cutoff, and replay the calculation independently before allocating. |
| Case 121, treatment content | The treatment gives buyers a specific size cue earlier. Keep offer and placement fixed. The $60 test fits the $62 post-rollout balance. | Budget arithmetic passes. The treatment uses generic opening-copy language without a size cue. | Generate a concrete wording or scene from the request and control creative. Require reviewers to check that the proposed change answers the client's question. |
| Counterfactual, causal overreach | The audit flags a fabricated claim that the opening alone caused the entire improvement. | The audit reports no hard error after the claim is inserted. | Check causal language against the comparison's assignment design and controlled variables. Verify detection against both causal-overreach and clean descriptive controls. |

Run `python judging_fixtures.py /path/to/Verdant` with the checkout, its dependencies, and a matching `code.zip` and `output.csv` in its root. The default fixture command reads the run manifest directly. Use `--archive PATH` to verify a specific packaged draft. The fixture runner reads the submission and mutates copied rows in memory.

The implementation following this review addresses all three findings. The signed-term fixture verifies the two dated values, the proposed-test fixture checks the requested cue, and the causal fixture now includes both the original mutation and a recorded comparison where multiple attributes varied.

## Verification after the fixes

Run `20261212T182506Z-76da993c` generated 500 plans with 0 hard failures and 500 review warnings. The combined verification passed all 18 tests and all 13 fixtures. The evaluator rejected the original causal claim in case_37 and the masked copy-and-CTA comparison in case_77. All seven evaluator self-test mutations were detected.

## Follow-up on the independent audit

The expanded fixture suite checks the full-reservation decision in case_59,
routing bounds for both fixed-cohort cases, the flagged request suffix,
and two evaluator mutations that keep identifiers valid while altering claims.
The analyzed A/B findings now include spend, qualifying outcomes, and secondary
counts. The evaluator recomputes those figures from each arm's assigned deliveries.

The override regression covers a detected instruction followed by a forged
contract clause. The prefix rule does not establish resistance to arbitrary
instructions or fabricated business facts. Routing bounds are reported
separately from observed secondary metrics. Pending observations still block
rollout for the affected pair. Full live model evaluation, blind gold, and raw
session export remain open submission requirements.

<!-- model-evidence:start -->
## Load-bearing model evidence

Scored baseline: 500 cases; 0 model calls; 106 rows with comparisons and 447 with creative recommendations. The 30-case deterministic replay matched those output fields in 30 cases. The baseline CSV hash and call ledger were checked.

Full offline replay: `{"cases": 500, "matches": {"comparisons_json": 500, "creative_recommendations_json": 500}, "passed": true, "provenance_errors": 0, "run_id": "20261212T201907Z-9ce81cab", "verified_zero_calls": true}`.

Paired model-off evidence: `{"comparisons_json": {"eligible_rows": 12, "model_rows": 0}, "creative_recommendations_json": {"eligible_rows": 27, "model_rows": 0}}`.

Decision Delta: unmeasured; approved live model-on run pending.

Model-on source ratios: `null`.

Verbatim quote coverage: `null`.

Judge matrix: `null`.

Live model contribution unmeasured; no load-bearing claim.

23/27 fixture checks passed
<!-- model-evidence:end -->
