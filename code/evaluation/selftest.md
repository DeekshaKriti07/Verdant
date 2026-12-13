# Evaluator fault-injection self-test

| Fault | Detected | Errors |
|---|---|---|
| cap_and_budget_breach | True | Decision: budget conservation; Decision: scope cap |
| fabricated_ID | True | Evidence: source absent/foreign/future invented-record |
| foreign_scope | True | Evidence: foreign allocation pair; Decision: ineligible scope; Evidence: undelivered allocation; Evaluator exception: KeyError: 'foreign-scope' |
| test_cost_deducted_from_unallocated | True | Decision: budget conservation; Decision: negative unallocated |
| wrong_primary_zero | True | Reasoning: primary recompute ad_09@scope_1379 |
| foreign_comparison | True | Reasoning: comparison catalog verification: missing recorded comparisons; Evidence: composite comparison-arm identity |
| causal_overreach_in_rationale | True | Reasoning: unsupported causal claim in rationale |

Unmodified row hard-check errors: 0
The causal-language guard covers the injected claim. These mutations do not establish coverage of every semantic claim.
