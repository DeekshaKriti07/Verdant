# Master prompt from supplied Plan G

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

## Superseding operator policy

Unsettled secondary is always null. Counts-only monotonic breach inference is withdrawn. No bounds without verified guarantees and operator approval. All Plan G facts require reproduction.
