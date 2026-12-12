# Evaluator fault-injection self-test

| Fault | Detected | Errors |
|---|---|---|
| cap_and_budget_breach | True | Decision: budget conservation; Decision: scope cap; Decision: ad/scope cap |
| fabricated_ID | True | Evidence: source absent/foreign/future invented-record |
| foreign_scope | True | Evidence: foreign allocation pair; Decision: ineligible scope; Evidence: undelivered allocation; Evaluator exception: KeyError: 'foreign-scope' |
| test_cost_deducted_from_unallocated | True | Decision: budget conservation |
| wrong_primary_zero | True | Reasoning: primary recompute ad_98@scope_655 |
| foreign_comparison | True | Evidence: composite comparison-arm identity |
| causal_overreach_in_rationale | False | BLIND SPOT |

Unmodified row hard-check errors: 0
Rationale causal-overreach requires semantic audit; no model judge ran. This self-test is incomplete relative to A16.
