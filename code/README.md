# VERDANT — evidence-gated campaign baseline

**Status: runnable offline baseline, not a completed or accepted submission.**
All generated rows require review. Arbitrary free-text terms, semantic media interpretation, and independent model judging remain open.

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
run; the optional model sample mode starts a fresh call ledger.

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
- Briefs: load the local brief by its declared campaign ID and make it available
  to test design. Detect forbidden overrides in brief, request, and ad copy.
- Comparisons: calculate metrics from each recorded arm’s delivery set, and
  compare observed creative and placement attributes. Keep findings descriptive.
- Test proposals: use a delivered control and an eligible placement, state the
  fixed variables and switching rule, and add explicit per-arm media and setup
  costs. Test affordability uses the post-rollout balance. Deadline feasibility
  remains unknown unless delivery duration and reporting lag are specified.
- Creative: decode local images in carousel order and extract opening frames at
  recorded timestamps. The run traces include hashes and dimensions. Creative
  recommendations draw on exact copy or recorded playback windows.
- Evaluator: separate pandas/raw-SQLite path, no agent imports. Checks file order,
  accounting, eligibility, caps, metric pooling, cutoff-constrained native references,
  selected statuses and composite comparison-arm identity. WARN reflects substantial
  unimplemented semantic checks; no violation found does not establish truth.

The default scored run uses zero model calls. To trial model-assisted test
design, supply `--model-config /path/to/config.json` and a separate
`--requests` CSV of at most 10 sample cases. The JSON accepts `provider`,
`base_url`, `bulk_model`, `strong_model`, and `approved`. The provider key is
read from `GROQ_API_KEY` in the environment or the Git-ignored repository-root `.env`.
List accessible Groq models with `python3 code/tools/list_models.py` before
choosing a model. Use `--output sample-output.csv --no-evaluate` to keep the scored
CSV and evaluation reports intact. The model selects one supported variable;
code handles budget, limits, scope, and fallback.

The inference client allows up to two concurrent operations. It retries HTTP
429 and timeouts up to three times, following `Retry-After` when present or
using exponential backoff with jitter. Retries stay on the selected model.
Failed attempts append sanitized metadata to the run's `failures.jsonl`.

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

The prior baseline measurements are in docs/, evaluation/ and runs/. Its sample allocation match was
37/37, coverage 37/37 and checked metric fields 2978/2978 after a generic count-
serialization fix. Exact evidence sets match only 2/37. This is not full answer
accuracy. Folds are descriptive partitions, not an independent holdout because
prior planning already saw all samples. Blind gold has not been supplied or read.

## Model usage, costs and nondeterminism

The offline run has zero model calls and no model cost. usage_report.md is generated
from that run's calls.jsonl, bound to output SHA-256. No synthetic calls or token
estimates are represented as measured usage. Any future paid run needs a measured
small-run token estimate, approved models and hard cost cap. The sample mode limits the number of inputs. It does not enforce a full-run cost cap.

Determinism was measured on the first 20 cases, three times each. See
`docs/determinism.json`; this is not a claim of semantic correctness.

## Packaging and blocked requirements

`tools/preflight.py --package-draft` makes a draft code.zip with code contents at
archive root. It deliberately does not fabricate a session export or transcript
ZIP. Dataset files and media are external inputs, not inside code.zip. Extract
contents into `code/` beside dataset/ before running the documented command.

Remaining: live model validation, model Contract and ablation, resolver and counters,
semantic media reading and narration, independent judge calibration, blind gold, full requested
mutation matrix, request-content completeness, checkpointed paid run/cost cap,
independent fresh-context Judge, all acceptance gates and operator final sign-off.
The hosted session export must be supplied through the tool's supported export
once the session closes. No code.zip or 500-row CSV establishes completion alone.

## Groq Contract study and fixture build order

Use `python3 code/tools/contract_study.py --cohort pilot` for a no-network
10-case estimate. `--cohort samples` and `--cohort net_value` estimate the
37 sample and 52 scored net-value requests, respectively. Once authorized,
`--approve-live` executes the selected study, and a full cohort additionally
requires `--approve-full-cohort`. Keep the Groq key in the environment or root
`.env`. The study writes per-field agreement, disagreements, token usage and
a conservative review queue under its own run directory. Retrieval and strict
extraction are separate calls. The adjudicator and different-family judge
review disagreements without applying unverified figures.

Build a fresh draft with `python3 code/main.py`, then run
`python3 judging_fixtures.py .`. The fixtures read the current run manifest and
need no archive. For packaging, run `python3 code/tools/preflight.py --package-draft`
and pass the emitted archive path to `python3 judging_fixtures.py . --archive PATH`
to verify its manifest and verdicts against the CSV. Preflight exit 2 denotes an
unaccepted draft, even when packaging succeeds. Use
`python3 code/tools/refresh_gates.py` after a scored run to refresh bounded
checks with command evidence. It never promotes stage acceptance.

### Load-bearing model fixtures

Run `python3 judging_fixtures.py . --update-model-review` against an existing
offline scored run to reproduce the 30-case model-off subset and print the
approval estimate. Four live checks are reported as skipped until explicitly
authorized. The model-on comparison uses the identical frozen cohort; the
source-rate threshold is 20% for each eligible content field, with a required
increase over model-off. Recorded historical A/B figures remain code-computed.

After separate approval, `--live-model-evidence` requires a local Groq key and
writes paired CSVs, trace tags, the call ledger, quote probes and blinded judge
predictions under the new evidence run directory. Quote probes include five
original signed-term clauses and five synthetic, equivalent paraphrases that
the deterministic reader misses. The judge uses ten published reference
plans and ten blinded corrupted copies. Undefined precision is reported as
null. Model-driven changes caused by a conservative hold do not establish
improved decisions.

## Quota-safe resumable runs

Offline: `python3 code/main.py`. Live calls require an explicitly approved Free-tier JSON CallConfig with verified remaining quotas and reset timestamps; use `--model-config /path/to/private-config.json`. Never commit that private configuration if it contains credentials. Credentials are loaded separately from GROQ_API_KEY or the repository-root .env.

A quota pause returns exit 3 and prints its run ID. Completed cases are saved atomically under `code/runs/<run-id>/cases/`. Resume with the same arguments plus `--resume-run <run-id>`. Request content, all dataset files, output destination, and model policy must match. Remaining quota windows may be updated after confirmation. Every resumed session appends to the same call ledger; a completed run reports session count, stage participation, endpoint calls, cache hits, reported tokens and list-price equivalent separately. No full output is written while paused. An abrupt interruption inside a call can leave provider usage unknown; do not infer a zero charge or exact usage for such a call.

The former 10-case model-run restriction has been removed; approval and quota checks remain mandatory. This is tested with simulated quota pauses, not a verified live provider run. Template narration remains intentional.

## Independent semantic judgment

`--semantic-judge` is an opt-in stage on an already approved Free-tier model configuration. It requires judge_model from a different model family. The judge receives the case-scoped cutoff-valid source records and the exact output row. A canonical parsed-response digest is recorded in the call ledger; the trace binds that response to the exact row hash. The evaluator requires a successful metered response, matching configured model, prompt hash, response hash and valid cited evidence IDs. Only an error-free case with a valid judge PASS and no open review reasons can become PASS. A judge can never erase a deterministic FAIL. Missing, unavailable or invalid semantic judgment is not accepted as PASS. Quota pauses retain the existing run and cache.

No live stage runs by default. The synthetic unit tests prove the transport/verification mechanics; they do not prove model quality, calibration or live coverage. Estimate and approve token use before enabling this stage.

## Approved ten-case Free-tier pilot

The operator approved the unknown-provider-balance mode explicitly: total LOCAL reservation caps of 60,000 tokens for the bulk reader, 60,000 for the stronger reviewer, and 30,000 for the independent-family auditor, with HTTP 429 pauses permitted. These are total study caps across all resumes; they are not remaining Groq daily quotas and never auto-refill. The supplied account maximum snapshot supplies per-minute ceilings. A separate persistent quota ledger records this specific approval.

Run only after that approval:

```bash
python3 code/tools/contract_study.py --cohort pilot --approve-live --use-approved-local-budget
```

Rerunning the same command automatically reuses its study ID and completed cases. Source, prompt, data, or model-policy changes refuse resume. A quota pause returns exit 3 with the run ID and resume command. Partial successful calls are cached within that run. Completed comparisons and the conservative conflict review queue are checkpointed; per-case/per-model usage comes from the real call ledger. This pilot never rewrites the scored output.csv or latest.json. The same approval cannot expand to samples, net_value, or the full live fixture study.

The paired evidence fixture harness separately supports `--resume-model-evidence <evidence-run-id>` with `--live-model-evidence` after its own budget approval. It checkpoints paired outputs, quote probes and judge calibration independently, preserves partial actual calls, and keeps unfinished live checks SKIP. It does not overwrite completed judging-review evidence on a quota pause. Its predicates and numerical thresholds are unchanged.

Vision reads send up to two sampled frames in separate one-image requests rather than a combined request that cannot fit the conservative 8K TPM reservation. Each resulting recommendation cites its own frame source. Narration stays templated.
