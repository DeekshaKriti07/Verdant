# VERDANT — Phase 0, partial audit

Checkout: /home/user/Verdant; origin DeekshaKriti07/Verdant; branch verdant-build.
Earlier scaffold is not imported. Plan G claims are hypotheses, not proof.

Reproduce raw evidence:

    python3 code/tools/phase0_inventory.py

Full captured stdout: `code/docs/phase0_inventory.txt`. Every SQLite table's
columns, types, row count and primary-key flags: `data_dictionary.md`.
The inventory opens databases read-only and does not generate output.csv.

| Item | Verdict | Evidence / remaining work |
|---|---|---|
| H1 | UNVERIFIED | Allocator probe and field-level comparison not implemented. |
| H2 | PASS | objective counts: net_value 52, cost_per_outcome 418, max_confirmed_outcomes 30; >= 10. |
| H3 | UNVERIFIED | Formula and blank-value terms not recomputed. |
| H4 | UNVERIFIED | Coverage joins not performed. |
| H5 | UNVERIFIED | Schemas inspected; revision and settlement counts not performed. |
| H6 | UNVERIFIED | Question column exists; semantic rule classification outstanding. |
| H7 | UNVERIFIED | Published/effective columns exist; per-case cutoff joins outstanding. |
| H8 | PASS | Catalog: 8 text-only ads, 6 multiline paths; assets: 60 jpg, 28 mp4. |
| H9 | UNVERIFIED | Prefix counts extracted; native resolution and full format validation outstanding. |
| C sample conventions | UNVERIFIED | All 59 funded metric pairs have confirmed primary/secondary and true limit. Skipped-delivery audit outstanding. |
| D status derivation | UNVERIFIED | Raw-field reconstruction and examples outstanding. |

Sample unfunded pairs: 211 confirmed primaries; secondary statuses 147 confirmed,
64 pending; limit outcomes 96 false, 64 null, 51 true. These counts do NOT prove
strict completion-standard compatibility: excluded deliveries must still be audited.

## Read status
Fully read: AGENTS.md, README.md, problem_statement.md, three campaign briefs
(Amazon, Amul, Apple), attached Plan G.md. JSON guide visible in document batch.
The multi-document output was truncated: complete reading of trace instructions
and SUBMISSION.md in THIS checkout must be repeated. Prior checkout had trace
instructions available, but this is not a substitute for verifying current files.
Sample CSVs parsed fully for counts and status inventory; complete semantic review
of all sample requests, narratives and comparison fields remains outstanding.
MASTER_PROMPT.md absent; supplied conversation remains the source of directives.

## Open interpretation risk
A cumulative rate can recover as its denominator grows. Do not infer an irreversible
breach from numerator growth alone. The quoted counts-only rule needs a metric-
specific bound or a settled window; seek operator confirmation before implementing.

No pipeline built, no acceptance claimed, no paid calls or dependency installations.
Fresh-context Judge/subagents unavailable in current tools; no independent judgment
claimed. Hosted Arena export not exposed by current tools; trace export remains an
operator action and packaging blocker. Never fabricate a trace or usage report.

## Operator reconciliation — 2026-12-12

The operator withdrew “counts only grow.” Superseding policy: start without
bounds; every unsettled secondary claim is null, never true or false. A future
bound implementation requires verified cohort and revision guarantees, a scored
case impact count, and operator review first. Closed-window arithmetic alone
does not prove finality. Plan G remains an historical hypothesis document, not
superseding policy. It is now copied verbatim to the repository root.

Command: `python3 code/tools/secondary_window_probe.py`
Raw output: `code/docs/secondary_window_probe.txt`.

- 2,193 secondary rows total; 2,116 have both counts non-null. All 2,116 satisfy
  delivery_date + window_days <= reported_on; 0 exceptions, 0 missing joins.
- Observed window_days set is [2,3,4,5,6,7,8], not the supplied 3–8 range.
- H7 PASS: scored requests joined by case_id -> scope_id -> delivery_id -> report,
  without campaign, eligibility, event or latest-version filters, have 54 outcome
  and 11 secondary rows reported after as_of. All are distinct report IDs.
- Ad limits join by case_id -> scope_id: 116 reported after cutoff; 184 effective
  after cutoff; 184 after either cutoff. This explains 116 versus 184 for limits.
- The supplied secondary count 71 is not reproduced by this join. Its derivation
  remains open; do not tune filtering to match it.
- Two shrinking revisions, stable denominators and H1 37/37 are operator-supplied
  findings, not yet independently reproduced in this checkout.
- ad_limits.reason may mix costs and creative directions: route permitted
  interpretation through quote-verified Contract. Never use it to override caps.
- Comparison arms use composite identity (comparison_id, arm_id).
- No bound-change count claimed; bound eligibility/guarantees not established.
- Reported local commit 28b3397 is not the current checkout commit (44cc3a7).
  No push or remote mutation attempted.

## Reproduced baseline and extended probes

Supersedes earlier UNVERIFIED entries only for the measured portions:

| Item | Result | Command / evidence |
|---|---|---|
| H1 allocations | PASS | `python3 code/tools/h1_probe.py`: 37/37 within $1; Wilson [0.9059,1.0]; zero allocation-policy changes for fit |
| H3 | PASS for tested formula | `phase0_extended.py`: 52 net-value, 16 blank; sample formula 16/16 |
| H4 | PASS on samples | `h1_probe.py`: metric-pair coverage 37/37 |
| H5 | PASS | `phase0_extended.py`: 167 multi-version delivery/event/stage groups, 62 outcome rows settling after publication |
| H6 | UNVERIFIED | Semantic classification of free-text requirements remains open |
| H9 | PARTIAL | Native emitted refs resolve under evaluator; exact sample sets match 2/37, not full format/detail equivalence |
| C | PASS for missing-input audit | No funded sample pair had a delivery missing required count inputs; all 59 funded pairs establish true in baseline |
| D | PARTIAL | Sample examples recorded; primary confirmed uses published nonnull matching event with no future settles_on; secondary confirmed also requires delivery_date+window_days <= cutoff; null numerator/future settlement maps pending. No samples establish partial_window conventions |

Metrics subfield match now 2978/2978. Initial eight differences were missing
secondary numerator/denominator serialization. Added pooled counts generically;
no case-specific rule. Extra creative/comparison/evidence/text fields are NOT
included in this perfect metric match. Folds are not blind validation.

Two secondary revisions shrink counts; denominator growth 0 observed; window
length changes between versions 0. No monotonicity assumption adopted.

Full offline output is provisional: every case needs review, model paths disabled.
See acceptance.yaml: stages not accepted, full completion blocked. This document
must not be cited as proof of model-assisted or blind-gold performance.
