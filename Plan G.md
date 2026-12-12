# Plan G: Time Capsule, Contract, Proof

Orchestrate December 2026, "Are the Campaigns Working?"

**Core idea:** each case is solved inside a database that physically holds only what was known on `as_of`. The model proposes rules, code does the math, and every rule the model claims has to survive having its source sentence deleted.

## 1. Verified facts to build on

Checked against the official starter repo and its 37 worked plans.

| Fact | Result |
|---|---|
| Funded ads, scopes and amounts from a rules-only allocator | 37 of 37 (one rule was changed after a first run of 34) |
| `decision_metrics` rows = every (campaign ad, eligible scope) pair delivered by `as_of` | 37 of 37 |
| `net_value` = outcomes × (`outcome_value_usd` − `incentive_cost_usd`) − spend | 16 of 16 sample rows |
| `net_value` requests with a blank `outcome_value_usd` | 16 of 52 |
| Rows dated after `as_of` in scored cases (joined row counts) | 54 outcome, 11 secondary, 116 ad limit |
| `media_path` can hold several newline-separated images | Seen on DailyObjects and CHAGEE carousels |
| Media files | 60 jpg, 28 mp4; 8 ads are text only |

## 2. Defects in the previous plan

| Defect | Why it hurts | Plan G fix |
|---|---|---|
| "25 train, 12 held-out" | The allocator was already fitted on all 37, so the held-out score would be misleading | Blind gold set of new cases (section 5) |
| Authorizer denies base-table reads behind views | Views read base tables too, so a plain deny breaks them, and exceptions are fiddly | Per-case snapshot database |
| Two identical Clause Readers | Same model and prompt tend to share mistakes | One reader plus clause ablation |
| Judge calibrated on 37 samples | All 37 are good answers, so it never learns to fail one | Calibrate on injected faults |
| No `net_value` formula | 52 requests depend on it | Formula in solver, terms from the request |
| No rule for which metric rows to emit | Field-level score suffers | All eligible pairs |
| Carousels not handled | Images go uninspected | Split `media_path` on newlines |
| Nine layers plus Auditor | Too much to finish and to explain | Five stages |

## 3. Architecture

```text
request
  -> 1 CAPSULE   copy only eligible, published-by-as_of rows into :memory:
  -> 2 CONTRACT  LLM reads question + brief, returns overrides with quotes
                 -> ablation test on every override
  -> 3 SOLVER    code: metrics, filter, rank, allocate, flip points
  -> 4 STUDIO    cached media facts + A/B and test design
  -> 5 PROOF     claim graph -> CSV + rationale + verdict
```

### 3.1 Capsule

- For each case, build a fresh in-memory SQLite database from the source files.
- Copy only that case's scopes and rows published by `as_of`. For ad limits, also require `effective_on <= as_of`.
- Keep client and peer data in separate tables, so peer rows cannot enter a metric by accident.
- Count what was excluded and save it to the case trace. This is your leakage proof.
- The agent's tools query only the capsule.

### 3.2 Contract, with clause ablation

The reader returns a typed object. Empty means "use the default".

- Value per unit by ad, with effective date
- Minimum confirmed outcomes before funding
- Named reference delivery
- Scopes to include, exclude or reopen
- Order of bookings the request asks for
- Creative, comparison, forecast or test requested

Each override must quote the request or brief. Code checks that the quote exists word for word.

**Ablation:** delete the quoted sentence and read again. If the override is still there, the sentence did not cause it, so flag the case. Run this only on cases with overrides. It costs little and gives you a test that a model cannot pass by sounding confident.

Flagged cases go to a stronger model. If it still cannot settle them, use the more cautious plan, leave money unallocated and say why.

### 3.3 Solver

Default policy:

1. Eligible scopes, campaign ads, deliveries in the capsule.
2. Latest outcome and secondary report per delivery. Skip a delivery for funding if either has no value.
3. Pool counts per ad and scope. Apply the secondary operator, including `>=`.
4. Rank by cost per outcome, or by count for maximum-outcome requests.
5. Fill greedily within budget, scope cap, ad cap and capacity × cost per outcome. Several ads may share a scope.

For `net_value`, rank by net value per dollar and fund only positive value. With equal unit values this gives the same order as cost per outcome. With different values it may not. The samples have not settled this choice, so test it.

**Flip points:** for each funded pair, compute the smallest change that removes it: extra failures that break the limit, extra spend that loses the rank, or a cap that leaves it unfunded. Put the most relevant one in the rationale.

### 3.4 Studio

**Media, once per unique file**

- Images: objects, people, background, on-screen text. Treat a carousel as ordered frames.
- Video: scene-change frames plus segment boundaries, on-screen text with timestamps, transcript if there is speech.
- Every descriptor stores its asset path and timestamp. Hand-check at least 10.

**Comparisons**

- Code diffs the two arms to list `varied` and `held_fixed`, then checks this against the recorded test design.
- Credit one element only if it is the sole difference.
- Code computes arm costs, fees, `available_for_test_usd`, `fits_budget` and `fits_deadline`.
- Test cost never reduces `unallocated_budget_usd`.

### 3.5 Proof

Every number in the output is a node:

```json
{"id": "m17", "value": 2.84, "op": "spend / outcomes",
 "inputs": ["delivery_86", "outcome-report_172"]}
```

- The CSV is serialized from these nodes.
- The narrator writes text using node IDs. Code inserts the values, so the model never types a number.
- Evidence refs follow the sample habit: case, outcome and secondary report for each metric row, then scopes, limits, deliveries, tests and segments that changed the decision.
- Metric rows include `spend_usd` and `qualifying_outcomes`. Round money and rates to 2 decimals.

## 4. The evaluator

It reads the output, traces and raw databases. It does not import agent code.

| Level | Checks | Model cost |
|---|---|---|
| L1 Contract of the file | Schema, order, JSON, 500 unique IDs | None |
| L2 Money | Sum equals budget, caps, eligibility, limit respected | None |
| L3 Truth | Recompute each metric, replay each citation, check cutoff | None |
| L4 Behaviour | Mutations on the solver | None |
| L5 Judgment | Creative grounding, A/B reading, rationale fit | Yes |

**Mutations:** add a great result dated after `as_of` (no change); inflate clicks (no change); rename ad IDs (same plan, new names); push the winner over its limit (loses funding); lower a cap (spend drops); halve the budget (still reconciles).

**Prove the evaluator works:** inject known faults into copies of good plans: a leaked row, an overspend, a fake citation, a peer metric used as client evidence, a wrong causal claim. Report how many each level catches. This table is stronger than 500 PASS lines.

Each case verdict has three parts (evidence, reasoning, decision), then PASS, WARN or FAIL with reasons.

## 5. Blind gold set

1. Pick 20 scored requests with varied wording: net value, minimum sample, test, creative and named-delivery asks.
2. Work out the answer by hand **before** running the agent on them.
3. Freeze the file, then score the agent.
4. Report the result as it is, including misses.

Use it only to evaluate. The agent must never read it. If you change logic because of a miss, say so and treat that case as no longer blind.

## 6. Build order

Stop at any gate and you still have something to submit.

| Step | Build | Gate | Rough hours |
|---|---|---|---|
| 1 | Capsule, solver, serializer | 500 valid rows with no model | 4 |
| 2 | L1 to L4 evaluator, fault injection | All injected money and truth faults caught | 3 |
| 3 | Contract and ablation | Every override quoted and tested | 4 |
| 4 | Media cache, comparisons, tests | Timestamps hand-checked | 4 |
| 5 | Narrator, L5 judge, blind gold | Misses explained | 3 |
| 6 | Full run, reports, zips | Reports match the submitted run | 2 |

Package a valid submission after step 3, then improve it.

**Cost control:** read media once per file, ablate only overridden cases, send only flagged cases to the strong model. A working guess is a few million tokens in total; measure on 20 cases before the full run.

## 7. Demo story for the interview

1. "Here is a case where a later report was excluded by the capsule."
2. "Here is a clause the model found, and what happened when I deleted it."
3. "Here is the flip point that would change this plan."
4. "Here are faults I planted, and which the evaluator missed."
5. "Here is where my agent is still wrong."

State plainly that the baseline and design came from a chat assistant, and record that in `log.txt`.

## 8. Master prompt

```text
You are the lead engineer on HackerRank Orchestrate Dec 2026 in this repo.
Read AGENTS.md, agent_trace_instructions.md, README.md, problem_statement.md,
SUBMISSION.md, dataset/output_json.md, both sample files and every SQLite schema.
Follow AGENTS.md logging from the first turn. Then read "Plan G.md" and build it.

GOAL: `python3 code/main.py` writes root output.csv (500 rows) plus
code/evaluation/evaluation.md and usage_report.md.

ORDER: capsule, solver, serializer; evaluator L1-L4 and fault injection;
contract and ablation; media, comparisons, tests; narrator, judge; full run; packaging.

NON-NEGOTIABLE
- Treat the facts and default policy in Plan G as hypotheses: reproduce them first.
- No case IDs, ad IDs or sample answers in logic. Never hand-edit output.csv.
- Only capsule data reaches the agent. The evaluator imports no agent code.
- The model never calculates or types an amount.
- Missing or pending is null, never 0.
- Never read the blind gold file from agent code or while changing the agent.
- Log every model call; generate usage_report.md from that log. Submitted
  output.csv and usage report must come from the same run.
- No secrets in files, logs or traces.

After each step, run tests and report pass counts, failing cases with cause, and
open risks. Ask before any full paid run, deletion, upload or submission.
When the data contradicts the plan, show me the evidence and your proposed change.
```

## 9. Limits of this plan

- It is designed around the stated criteria and the data. I have no verified information on past winners, and no plan can promise a win.
- The 37-of-37 result covers allocations only. Metrics values, citations, comparisons and text still need field-level checks.
- Clause ablation shows that a sentence drives an override. It does not show the override was read correctly. The blind gold set covers part of that gap.
