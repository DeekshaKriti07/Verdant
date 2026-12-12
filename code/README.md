# VERDANT — evidence-gated campaign baseline

**Status: runnable offline baseline, not a completed or accepted submission.**
All generated rows require review. The agent does not yet adjudicate arbitrary
free-text contract terms, inspect media semantically, price proposed tests, or
run a model judge. Do not execute its bookings without that review.

## Setup and reproduction

From repository root, with Python 3.11+:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r code/requirements.txt
.venv/bin/python code/main.py
```

On Windows use `.venv\Scripts\python.exe`. Once dependencies are available,
`python3 code/main.py` is the one-command entrypoint. It writes root `output.csv`,
a unique run directory with manifest, scored traces, failures and real empty
call ledger, then generates both evaluation reports. It never edits dataset/.
No API key or paid service is needed for the baseline. Re-running creates a new
run; it does not resume paid model work (paid pipeline not integrated).

The CSV uses the eight official columns, request order, compact JSON and LF.
The writer validates Pydantic schemas and writes atomically. Null is preserved.
Money bounds use Decimal and round allocations down to cents.

## Architecture and boundaries

- Capsule: materialized case-specific SQLite DB; client and peer catalogs separate.
  Source databases opened read-only, detached before agent metrics execute.
  Delivery/publication/effective cutoffs enforced; excluded-row counts traced.
- Metrics: qualifying event + outcome stage, latest published version, pooled
  numerators/denominators, explicit null semantics, unsettled secondary always null.
  No bound inference. Missing one delivery's evidence blocks the full pair.
- Solver: CPO ascending; confirmed-outcome count descending; net value/spend
  descending with positive value required. Scope and pair-specific ad limits and
  capacity bound rollout. Unknown free-text-only value terms yield no value/funding.
- Ledger: native source IDs and reproducible recipes. No sample answers in logic.
- Comparisons: native composite comparison/arm identities; descriptive full-ad
  findings only when pooled records exactly fit recorded arms. No isolated-element
  causal attribution. No proposed tests yet.
- Creative fallback: exact catalog copy as control; no claims of image/video reading.
- Evaluator: separate pandas/raw-SQLite path, no agent imports. Checks file order,
  accounting, eligibility, caps, metric pooling, cutoff-constrained native references,
  selected statuses and composite comparison-arm identity. WARN reflects substantial
  unimplemented semantic checks; no violation found does not establish truth.

`config/` and versioned prompt declare planned policy/model settings. Model config
is NOT wired into the offline run. `agent/llm.py` is an untested opt-in transport,
not evidence of a working load-bearing model pipeline. No model IDs are guessed.
The policy YAML documents the implemented baseline; it is not a runtime switch.

## Inspect and test

```bash
PYTHONPATH=code .venv/bin/python -m pytest code/tests -q
python3 code/tools/h1_probe.py
python3 code/tools/phase0_inventory.py
python3 code/tools/phase0_extended.py
python3 code/tools/secondary_window_probe.py
python3 code/tools/determinism.py
python3 code/tools/explain.py <case_id>
python3 code/evaluation/accept.py --stage S1
python3 code/evaluation/selftest.py
.venv/bin/python code/tools/media_spotcheck.py
python3 code/tools/preflight.py
```

`accept.py --stage S1` intentionally exits 2 when checks find no hard failure but
full acceptance is unestablished. Exit 0 from its default baseline mode means
implemented hard checks did not find a failure, NOT stage acceptance.
Self-test reports blind spots; currently it misses narrative causal overreach.

Measured results are in docs/, evaluation/ and runs/. Sample allocation match is
37/37, coverage 37/37 and checked metric fields 2978/2978 after a generic count-
serialization fix. Exact evidence sets match only 2/37. This is not full answer
accuracy. Folds are descriptive partitions, not an independent holdout because
prior planning already saw all samples. Blind gold has not been supplied or read.

## Model usage, costs and nondeterminism

The offline run has zero model calls and no model cost. usage_report.md is generated
from that run's calls.jsonl, bound to output SHA-256. No synthetic calls or token
estimates are represented as measured usage. Any future paid run needs a measured
small-run token estimate, approved models and hard cost cap. The transport alone
does not enforce a complete budget cap and must not be enabled for bulk work yet.

Determinism was measured on the first 20 cases, three times each. See
`docs/determinism.json`; this is not a claim of semantic correctness.

## Packaging and blocked requirements

`tools/preflight.py --package-draft` makes a draft code.zip with code contents at
archive root. It deliberately does not fabricate a session export or transcript
ZIP. Dataset files and media are external inputs, not inside code.zip. Extract
contents into `code/` beside dataset/ before running the documented command.

Remaining: model Contract+ablation, resolver and counters, load-bearing media
reading/test design/narration, model judge calibration, blind gold, full requested
mutation matrix, request-content completeness, checkpointed paid run/cost cap,
independent fresh-context Judge, all acceptance gates and operator final sign-off.
The hosted session export must be supplied through the tool's supported export
once the session closes. No code.zip or 500-row CSV establishes completion alone.
