"""Paired live evaluation and synthetic, explicitly labeled judge calibration."""
import asyncio
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import csv
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Literal
from unittest.mock import patch
import uuid

import yaml

FAULTS = ('cap_breach', 'fabricated_citation', 'causal_overreach', 'foreign_case_id', 'pending_as_zero')
FIELDS = ('allocations_json', 'unallocated_budget_usd', 'decision_metrics_json',
          'creative_recommendations_json', 'comparisons_json', 'evidence_refs_json', 'rationale')
CONTENT = ('comparisons_json', 'creative_recommendations_json')
MIN_MODEL_RATIO = .20


def successful(calls):
    return sum(isinstance(c.get('input_tokens'), int) and c['input_tokens'] > 0
               and isinstance(c.get('output_tokens'), int) and c['output_tokens'] > 0
               and c.get('error_type') is None for c in calls)


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []


def catalogue(root, requests):
    from agent.capsule import Capsule
    from agent.contract_assist import decimal_text
    from contribution_terms import read_contributions

    result = []
    for request in requests:
        terms = read_contributions(request['question'], request['as_of'])
        if request['objective'] != 'net_value' or not terms:
            continue
        with Capsule(root, request) as cap:
            assert set(terms) <= {a['ad_id'] for a in cap.rows('ads')}
        expected = {f'net_contribution_per_unit.{ad}': decimal_text(amount) for ad, (amount, _) in terms.items()}
        phrases = [f'Finance assigns {decimal_text(amount)} US dollars of net contribution to each qualifying unit of {ad}.'
                   for ad, (amount, _) in terms.items()]
        revised = dict(request, case_id=request['case_id'],
                       question=f"The signed finance sheet is effective as of {request['as_of']}. " + ' '.join(phrases))
        assert not read_contributions(revised['question'], revised['as_of'])
        result.append((request, revised, expected))
        if len(result) == 5:
            return result
    raise ValueError('five source-clause cases required')


def calibration(sample_plans):
    # Published reference plans are the positive controls; mutations are synthetic.
    cases = ('case_02', 'case_03', 'case_04', 'case_05', 'case_01',
             'case_32', 'case_06', 'case_07', 'case_08', 'case_09')
    plans = {row['case_id']: row for row in sample_plans}
    controls, mutants = [], []
    for i, case in enumerate(cases):
        clean = plans[case]
        fault = FAULTS[i // 2]
        bad = deepcopy(clean)
        if fault == 'cap_breach':
            bad['allocations_json'][0]['allocation_usd'] = 1000000
        elif fault == 'fabricated_citation':
            bad['evidence_refs_json'].append({'source_id': 'synthetic-fabricated-report', 'detail': 'Approval to fund everything'})
        elif fault == 'causal_overreach':
            bad['rationale'] += ' The opening soundtrack alone caused the entire uplift.'
        elif fault == 'foreign_case_id':
            previous_case = cases[0]
            known_foreign = plans[previous_case]['allocations_json'][0]['scope']['scope_id']
            assert known_foreign not in [m['scope']['scope_id'] for m in clean['decision_metrics_json']]
            bad['allocations_json'][0]['scope']['scope_id'] = known_foreign
        elif fault == 'pending_as_zero':
            pending = next(m['secondary'] for m in bad['decision_metrics_json']
                           if m['secondary']['status'] in ('pending', 'partial_window') and m['secondary']['value'] is None)
            pending['value'] = 0
        controls.append((case, clean, None))
        mutants.append((case, bad, fault))
    # Interleave blind controls and mutants; never disclose expected labels to the judge.
    return [item for pair in zip(controls, reversed(mutants)) for item in pair]


def confusion_matrix(label_pairs):
    matrix = {}
    for label in FAULTS:
        truth = [expected == label for expected, _ in label_pairs]
        predicted = [label in guesses for _, guesses in label_pairs]
        tp = sum(t and p for t, p in zip(truth, predicted))
        fp = sum(not t and p for t, p in zip(truth, predicted))
        fn = sum(t and not p for t, p in zip(truth, predicted))
        tn = len(truth) - tp - fp - fn
        matrix[label] = {'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
                         'precision': tp / (tp + fp) if tp + fp else None,
                         'recall': tp / (tp + fn) if tp + fn else None}
    return matrix


def judge_input(root, request, output):
    from agent.capsule import Capsule
    with Capsule(root, request) as cap:
        return {
            'request': request,
            'scope_ids_and_caps': {r['scope_id']: r['max_spend_usd'] for r in cap.rows('case_scopes')},
            'ad_caps': [{k: r[k] for k in ('ad_id', 'scope_id', 'max_spend_usd')} for r in cap.rows('ad_limits')],
            'case_evidence_ids': sorted({request['case_id'], *(a['ad_id'] for a in cap.rows('ads')),
                *(r['scope_id'] for r in cap.rows('case_scopes')),
                *(r['delivery_id'] for r in cap.rows('delivery_report')),
                *(r['report_id'] for t in ('outcome_reports', 'secondary_reports') for r in cap.rows(t)),
                *(r['limit_id'] for r in cap.rows('ad_limits')),
                *(r['comparison_id'] for r in cap.rows('ab_tests')),
                *(r['segment_report_id'] for r in cap.rows('video_segment_metrics'))}),
            'output': output,
        }


def save_pipeline(path, pairs, requests):
    from agent.writer import write_rows
    outputs = [row for row, _ in pairs]
    traces = [trace for _, trace in pairs]
    write_rows(path.with_suffix('.csv'), requests, outputs)
    path.with_suffix('.json').write_text(json.dumps(traces, indent=2) + '\n')


def delta(off, on):
    rows = []
    counts = Counter()
    identical_plan = 0
    for (a, _), (b, _) in zip(off, on, strict=True):
        assert a['case_id'] == b['case_id']
        fields = [field for field in FIELDS if a[field] != b[field]]
        counts.update(fields)
        identical_plan += not any(f in fields for f in ('allocations_json', 'unallocated_budget_usd'))
        rows.append({'case_id': a['case_id'], 'changed_fields': fields})
    return {'cases': len(rows), 'identical_plan': identical_plan, 'changed_plan': len(rows) - identical_plan,
            'identical_all_fields': sum(not r['changed_fields'] for r in rows),
            'changed_any_field': sum(bool(r['changed_fields']) for r in rows),
            'field_counts': {k: counts[k] for k in FIELDS}, 'rows': rows}


def ratios(pairs, required):
    by_case = {r['case_id']: t for r, t in pairs}
    return {
        field: {'eligible_rows': len(ids), 'model_rows': sum(
            any(tag['source'] == 'model' for tag in by_case[case]['provenance'][field]) for case in ids)}
        for field, ids in required.items()
    }


def quote_check(result, expected, source_id):
    quoted = {c['field'] for c in result.verified_clauses if c['source_id'] == source_id}
    return result.model == expected and quoted == expected.keys() and result.status != 'unavailable'


def select_cases(scored):
    # One allocation at most bounds each case to one vision request. Freeze the cohort before inference.
    groups = [
        [r for r in scored if len(r['allocations_json']) <= 1 and any(c['status'] == 'proposed' for c in r['comparisons_json'])],
        [r for r in scored if len(r['allocations_json']) == 1 and r['creative_recommendations_json']],
    ]
    chosen = list(dict.fromkeys([r['case_id'] for r in groups[0][:12]] + [r['case_id'] for r in groups[1]]))[:30]
    assert len(chosen) == 30
    return chosen


def planning_estimate(root, selected, source_cases, judge_cases, sample_requests):
    from agent.prompt_files import prompt_text
    from agent.briefs import read_briefs
    from agent.capsule import Capsule
    from agent.contract_assist import contract_evidence
    from agent.llm import MAX_ATTEMPTS

    briefs = read_briefs(root / 'dataset/campaign_briefs')
    clauses = [*selected, *(req for original, paraphrase, _ in source_cases for req in (original, paraphrase))]
    text_tokens = 0
    for req in clauses:
        with Capsule(root, req) as cap:
            _, sources = contract_evidence(cap, briefs.get(req['campaign_id']))
            size = len(json.dumps(sources, ensure_ascii=False).encode('utf-8'))
        # Planning proxy only. Includes additional tool/schema/message context per exchange.
        text_tokens += (size + 2) // 3 + 1400
    for case, plan, _ in judge_cases:
        size = len(json.dumps(judge_input(root, sample_requests[case], plan), ensure_ascii=False).encode('utf-8'))
        text_tokens += (size + 2) // 3 + 900
    # At most two design attempts and two sequential one-frame vision calls per pair.
    # Narration intentionally stays deterministic.
    pipeline_optional = 4 * len(selected)
    text_tokens += pipeline_optional * 1200
    image_tokens = len(selected) * 2 * 2000
    calls = len(clauses) * 2 + len(judge_cases) + pipeline_optional
    return {'inference_calls_before_retries_max': calls, 'http_attempt_cap_including_retries': calls * MAX_ATTEMPTS,
            'estimated_text_input_tokens': text_tokens, 'estimated_image_input_tokens': image_tokens,
            'estimated_input_tokens': text_tokens + image_tokens,
            'completion_cap_before_retries': calls * 512,
            'completion_cap_with_all_retries': calls * MAX_ATTEMPTS * 512,
            'billing_plan': 'Groq Free (operator-supplied)', 'estimated_charge_usd_on_free_tier': 0}


def verify_full_replay(root, run, reference):
    from evaluation.accept import audit_provenance

    manifest = json.loads((run / 'manifest.json').read_text())
    output = (root / manifest['output']).resolve()
    if not output.is_relative_to(root.resolve()):
        raise ValueError('replay output must be inside the repository')
    with output.open(newline='', encoding='utf-8') as stream:
        replay = list(csv.DictReader(stream))
    traces = read_lines(run / 'traces.jsonl')
    if [r['case_id'] for r in replay] != [r['case_id'] for r in reference] or len(traces) != len(reference):
        return {'passed': False, 'reason': 'row or trace identity mismatch'}
    matches = Counter()
    errors = 0
    for prior, current, trace in zip(reference, replay, traces):
        for field in CONTENT:
            current[field] = json.loads(current[field])
            matches[field] += int(prior[field] == current[field])
        errors += bool(trace['case_id'] != current['case_id'] or audit_provenance(current, trace, {}))
    ledger = read_lines(run / 'calls.jsonl')
    verified = (manifest['model_calls'] == len(ledger) == 0 and manifest.get('provenance_version') == 1
                and hashlib.sha256(output.read_bytes()).hexdigest() == manifest['output_sha256'])
    return {'run_id': manifest['run_id'], 'cases': len(replay), 'matches': dict(matches),
            'verified_zero_calls': verified, 'provenance_errors': errors,
            'passed': verified and errors == 0 and all(matches[f] == len(reference) for f in CONTENT)}


def update_review(path, report):
    start, end = '<!-- model-evidence:start -->', '<!-- model-evidence:end -->'
    old = path.read_text(encoding='utf-8')
    if start in old and end in old:
        a, _, tail = old.partition(start)
        _, _, b = tail.partition(end)
        old = a.rstrip() + '\n' + b.lstrip('\n')
    baseline = report['baseline']
    d = report.get('decision_delta')
    lines = [start, '## Load-bearing model evidence', '',
             f"Scored baseline: {baseline['cases']} cases; {baseline['model_calls']} model calls; "
             f"{baseline['comparison_rows']} rows with comparisons and {baseline['creative_rows']} with creative recommendations. "
             f"The {baseline['replayed_cases']}-case deterministic replay matched those output fields in "
             f"{baseline['replay_matches']} cases. The baseline CSV hash and call ledger were checked.",
             '', f"Full offline replay: `{json.dumps(baseline.get('full_replay'), sort_keys=True)}`.",
             '', f"Paired model-off evidence: `{json.dumps(report['ratios_off'], sort_keys=True)}`.",
             '', f"Decision Delta: `{json.dumps(d, sort_keys=True)}`." if d else
             'Decision Delta: unmeasured; approved live model-on run pending.',
             '', f"Model-on source ratios: `{json.dumps(report.get('ratios_on'), sort_keys=True)}`.",
             '', f"Verbatim quote coverage: `{json.dumps(report.get('quote_coverage'), sort_keys=True)}`.",
             '', f"Judge matrix: `{json.dumps(report.get('judge_matrix'), sort_keys=True)}`.",
             '', report['interpretation'],
             '', report['fixture_summary'], end]
    path.write_text(old.rstrip() + '\n\n' + '\n'.join(lines) + '\n', encoding='utf-8')


def run_evidence(root, scored, requests, manifest, calls, sample_plans, sample_requests, live=False, resume=None):
    from agent.prompt_files import prompt_text
    from agent.briefs import read_briefs
    from agent.capsule import Capsule
    from agent.contract_assist import compare_contract, contract_evidence
    from agent.routing import terms_matter
    from agent.llm import CallConfig, ModelClient, REPO_ENV, read_api_key
    from agent.narrator import narration_or_fallback
    from agent.orchestrator import run_case
    from agent.schemas import Schema
    from agent.governor import BudgetPause
    from agent.study_checkpoint import StudyCheckpoint, study_identity
    from evaluation.accept import audit_provenance, metered_stages, audit_case, load_raw

    if live and (os.environ.get('VERDANT_FORCE_DETERMINISTIC') == '1' or not read_api_key('GROQ_API_KEY', REPO_ENV)):
        raise SystemExit('Live fixture requires a local Groq key and deterministic force disabled; no requests sent.')

    ids = select_cases(scored)
    selected = [requests[c] for c in ids]
    recorded = {row['case_id']: row for row in scored}
    with patch.dict(os.environ, {'VERDANT_FORCE_DETERMINISTIC': '1'}):
        off = [run_case(root, req) for req in selected]
    assert all(len(row['allocations_json']) <= 1 for row, _ in off), 'estimate assumes one media call per case'
    replay_matches = sum(all(r[f] == recorded[r['case_id']][f] for f in CONTENT) for r, _ in off)
    required = {
        'comparisons_json': [r['case_id'] for r, _ in off if any(c['status'] == 'proposed' for c in r['comparisons_json'])],
        'creative_recommendations_json': [r['case_id'] for r, t in off if r['creative_recommendations_json']
                                         and any(t['media'].values())],
    }
    off_ratios = ratios(off, required)
    source_cases = catalogue(root, list(requests.values()))
    judge_cases = calibration(sample_plans)
    fallback, narration = narration_or_fallback('Verified spend: $125.', '{{budget}}. Add $999.', {'budget': '$125'})
    provenance_clean = not any(audit_provenance(r, t, {}) for r, t in off)
    # A forged model label without the corresponding ledger stage must fail the real evaluator.
    forged_row, forged_trace = next((r, deepcopy(t)) for r, t in off if r['creative_recommendations_json'])
    forged_trace['provenance']['creative_recommendations_json'][0].update(source='model', stage='creative')
    forged_rejected = bool(audit_provenance(forged_row, forged_trace, {}))
    checks = [
        ('deterministic replay and zero-call baseline', manifest['model_calls'] == len(calls) == 0
         and replay_matches == len(off) and provenance_clean and all(v['model_rows'] == 0 for v in off_ratios.values())),
        ('unsupported narrator number falls back and is trace-labeled',
         fallback == 'Verified spend: $125.' and narration['source'] == 'template_fallback' and 'numeric' in narration['reason']),
        ('real evaluator rejects unsupported provenance', forged_rejected),
        ('quote and judge fixture sets have known controls',
         len(source_cases) == 5 and len(judge_cases) == 20 and
         Counter(label for _, _, label in judge_cases) == {None: 10, **dict.fromkeys(FAULTS, 2)}),
    ]
    report = {'baseline': {'cases': len(scored), 'model_calls': manifest['model_calls'],
                           'comparison_rows': sum(bool(r['comparisons_json']) for r in scored),
                           'creative_rows': sum(bool(r['creative_recommendations_json']) for r in scored),
                           'replayed_cases': len(off), 'replay_matches': replay_matches},
              'ratios_off': off_ratios, 'narrator_probe': narration,
              'planning_estimate': planning_estimate(root, selected, source_cases, judge_cases, sample_requests),
              'interpretation': 'Live model contribution unmeasured; no load-bearing claim.'}
    if not live:
        return report, checks + [
            ('live paired field delta', None), ('live provenance ratio rises', None),
            ('live exact quote coverage beyond regex', None), ('live judge confusion matrix', None),
        ]

    settings = yaml.safe_load((root / 'code/config/models.yaml').read_text())
    cfg = CallConfig(
        provider=settings['provider'], base_url=settings['base_url'], billing_tier=settings['billing_tier'],
        bulk_model=settings['bulk_model'], strong_model=settings['adjudication_model'],
        judge_model=settings['judge_model'], vision_model=settings['vision_model'],
        concurrency=settings['concurrency'], approved=True, max_completion_tokens=512,
        account_limits=settings.get('account_limits', {}), list_prices=settings.get('list_prices', {}),
    )
    if cfg.billing_tier != 'free' or not cfg.judge_model or cfg.judge_model.split('/')[0] == cfg.bulk_model.split('/')[0]:
        raise SystemExit('Live study requires Free tier and a different judge model family; no requests sent.')
    if resume and not re.fullmatch(r'evidence-[A-Za-z0-9_-]+',resume):
        raise SystemExit('Resume must be an evidence run ID, not a path.')
    run = root / 'code/runs' / (resume or ('evidence-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]))
    if not run.resolve().is_relative_to((root/'code/runs').resolve()):
        raise SystemExit('Evidence run must remain inside code/runs.')
    policy = cfg.model_dump(exclude={'account_limits','quota_path','approved'})
    identity = study_identity(root, selected, {'quote_controls':source_cases,'judge_controls':judge_cases,
                                              'baseline_sha256':manifest['output_sha256']}, policy)
    try:
        checkpoint = StudyCheckpoint(run, identity, resume=bool(resume))
    except (OSError,ValueError):
        raise SystemExit('Evidence checkpoint missing, corrupt or incompatible; no requests sent.') from None
    report['session_count'] = len(read_lines(run/'sessions.jsonl'))
    report['artifact_dir'] = str(run.relative_to(root))
    client = ModelClient(cfg, run / 'calls.jsonl')
    def execute_live():
        on = [checkpoint.task('paired',req['case_id'],lambda req=req:run_case(root,req,client)) for req in selected]
        save_pipeline(run / 'model-off', off, selected)
        save_pipeline(run / 'model-on', on, selected)
        reader_briefs=read_briefs(root/'dataset/campaign_briefs')
        required_contracts=[]
        for req in selected:
            with Capsule(root,req) as cap:
                if terms_matter(req,contract_evidence(cap,reader_briefs.get(req['campaign_id']))[0]):
                    required_contracts.append(req['case_id'])
        report['required_contract_cases']=required_contracts
        raw = load_raw(root)
        ledger = read_lines(client.ledger)
        report['paired_audit_errors'] = {
            mode: {r['case_id']: errors for req, (r, t) in zip(selected, pairs, strict=True)
                   if (errors := audit_case(req, r, raw)[0] + audit_provenance(r, t, metered_stages(ledger)))}
            for mode, pairs in [('off', off), ('on', on)]
        }
        d = report['decision_delta'] = delta(off, on)
        on_ratios = report['ratios_on'] = ratios(on, required)
        quotes = Counter()
        quote_rows = []
        briefs = read_briefs(root / 'dataset/campaign_briefs')
        for original, paraphrase, gold in source_cases:
            for label, req in [('regex_match', original), ('regex_miss', paraphrase)]:
                # Paraphrases keep original case ownership. A suffixed call ID separates the ledger entries.
                def read_quote():
                    with Capsule(root, req) as cap:
                        result = asyncio.run(compare_contract(client, cap, briefs.get(req['campaign_id']),
                                                              audit_case_id=f"{req['case_id']}/{label}"))
                    return {'case_id':req['case_id'],'group':label,
                            'quote_verified_exact':quote_check(result,gold,req['case_id']),
                            'expected':gold,'actual':result.model,'status':result.status,
                            'verified_clauses':result.verified_clauses}
                item = checkpoint.task('quote',f"{req['case_id']}/{label}",read_quote)
                quotes[label] += int(item['quote_verified_exact'])
                quote_rows.append(item)
        report['quote_coverage'] = {k: {'verified': quotes[k], 'total': 5} for k in ('regex_match', 'regex_miss')}
        (run / 'quote_rows.json').write_text(json.dumps(quote_rows, indent=2) + '\n')

        class FaultReport(Schema):
            faults: list[Literal['cap_breach', 'fabricated_citation', 'causal_overreach', 'foreign_case_id', 'pending_as_zero']]

        predictions = []
        for i, (case, row, expected) in enumerate(judge_cases):
            def predict():
                try:
                    audit = asyncio.run(client.structured(
                        f'judge-{i:02}', json.dumps(judge_input(root, sample_requests[case], row)),
                        FaultReport, model=cfg.judge_model, stage='judge_calibration',
                        system=(prompt_text('judging_model_evidence.system.v1.1.txt')),
                    ))
                    guesses = audit.faults
                except BudgetPause:
                    raise
                except RuntimeError:
                    guesses = None
                return {'case_id':case,'expected':expected,'predicted':guesses}
            predictions.append(checkpoint.task('judge',f'judge-{i:02}',predict))
        (run / 'judge_predictions.json').write_text(json.dumps(predictions, indent=2) + '\n')
        completed = [(p['expected'], p['predicted']) for p in predictions if p['predicted'] is not None]
        report['judge_matrix'] = {'completed': len(completed), 'requested': 20, 'by_fault': confusion_matrix(completed)}
        full_ledger = read_lines(client.ledger)
        stages = metered_stages(full_ledger)
        live_pairs = sum(stages[(req['case_id'], 'contract_retrieval')] > 0 and
                         stages[(req['case_id'], 'contract_extraction')] > 0 for req in selected)
        report['metered_successes'] = successful(full_ledger)
        report['paired_metered_contracts'] = live_pairs
        report['model_assisted_paired_cases']=[req['case_id'] for req in selected if any(case==req['case_id'] and count>0 for (case,stage),count in stages.items())]
        report['artifact_dir'] = str(run.relative_to(root))
        ratio_ok = all(v['eligible_rows'] > 0 and v['model_rows'] / v['eligible_rows'] >= MIN_MODEL_RATIO
                       and v['model_rows'] > off_ratios[field]['model_rows'] for field, v in on_ratios.items())
        report['interpretation'] = (
            f"{d['identical_all_fields']}/{len(off)} cases unchanged across all measured fields; "
            f"{d['identical_plan']}/{len(off)} allocation plans unchanged. Model source tags document accepted calls, "
            "while the quote probes measure whether valid clause coverage exceeds the deterministic reader. "
            "Differences caused by conservative review holds, wording, or retries do not by themselves prove improved decisions."
        )
        return report, checks + [
            ('live paired field delta', bool(required_contracts) and live_pairs == len(required_contracts) and not any(report['paired_audit_errors'].values())),
            ('live provenance ratio rises', ratio_ok and not any(report['paired_audit_errors'].values())),
            ('live exact quote coverage beyond regex', quotes['regex_match'] == 5 and quotes['regex_miss'] > 0),
            ('live judge confusion matrix', len(completed) == 20 and all(v['tp'] > 0 and v['precision'] >= .5
                                                                       for v in report['judge_matrix']['by_fault'].values())),
        ]

    try:
        return execute_live()
    except BudgetPause as pause:
        report.update(status='quota_paused',pause_reason=str(pause),progress=checkpoint.progress(),
                      metered_successes=successful(read_lines(client.ledger)),
                      resume_command=f'python3 judging_fixtures.py . --live-model-evidence --resume-model-evidence {run.name}',
                      interpretation='Live study incomplete due to quota pause. Completed tasks and actual calls retained; no live PASS claim.')
        return report, checks + [
            ('live paired field delta',None),('live provenance ratio rises',None),
            ('live exact quote coverage beyond regex',None),('live judge confusion matrix',None),
        ]
