"""Independent raw-data audit. Never imports agent modules. WARN is not acceptance."""
import argparse,csv,hashlib,json,re,sqlite3,sys
from collections import Counter, defaultdict
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'code'))
from contribution_terms import read_contributions
from request_rules import authorized_prefix, full_reservation, reservation_terms, reservation_value, routing_bounds

CATALOG = {'copy': 'ad_copy', 'CTA': 'cta', 'media': 'media_path'}
DIMENSIONS = ('country', 'region', 'audience', 'platform', 'channel', 'device', 'os', 'language', 'age_band')
PROPOSED_AXES = {'opening copy': 'copy', 'CTA label': 'CTA', 'image crop': 'media', 'video opening': 'media'}
CAUSAL_LANGUAGE = re.compile(
    r'\b(?:caused|causes|causal effect|solely responsible|attribut(?:e|es|ed|able)\s+(?:[\w -]+\s+)?to|'
    r'(?:alone|only)\s+(?:drove|led to|produced|improved)|(?:drove|led to|produced)\s+(?:all|the entire))\b',
    re.I,
)


OUTPUT_STAGES = {'comparisons_json': 'test_design', 'creative_recommendations_json': 'creative'}


def audit_provenance(row, trace, call_counts):
    """Validate per-object trace tags against the output and metered successful calls."""
    errors = []
    used = Counter()
    tags = trace.get('provenance', {})
    for field, stage in OUTPUT_STAGES.items():
        objects = row[field]
        entries = tags.get(field, [])
        if len(entries) != len(objects):
            errors.append('Evidence: provenance count mismatch for ' + field)
            continue
        for obj, entry in zip(objects, entries):
            digest = hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            if entry.get('sha256') != digest or entry.get('source') not in {'deterministic', 'template_fallback', 'model'}:
                errors.append('Evidence: invalid provenance for ' + field)
            if entry.get('source') == 'model':
                if entry.get('stage') != stage:
                    errors.append('Evidence: wrong model stage for ' + field)
                used[stage] += 1
    if trace.get('narration', {}).get('source') == 'model':
        used['narration'] += 1
    for stage, count in used.items():
        if count > call_counts.get((row['case_id'], stage), 0):
            errors.append('Evidence: model provenance lacks a metered successful ' + stage + ' call')
    return errors


def metered_stages(calls):
    return Counter((call['case_id'], call['stage']) for call in calls
                   if 'stage' in call and call.get('error_type') is None
                   and isinstance(call.get('input_tokens'), int) and call['input_tokens'] > 0
                   and isinstance(call.get('output_tokens'), int) and call['output_tokens'] > 0)


def catalog_attributes(ad, scope):
    return {**{key: ad[field] for key, field in CATALOG.items()},
            **{key: scope[key] for key in DIMENSIONS}}


def comparison_attributes(comparison, designs, ads, scopes, deliveries):
    if comparison['status'] == 'analyzed':
        rows = designs.get(comparison['comparison_id'], [])
        attributes = [catalog_attributes(ads[d['ad_id']], scopes[d['scope_id']])
                      for record in rows if (d := deliveries.get(record['delivery_id']))]
        if len(attributes) < 2:
            raise ValueError('missing recorded comparisons')
        fixed = {k for k in attributes[0] if len({a[k] for a in attributes}) == 1}
        varied = set(attributes[0]) - fixed
        return varied, varied or {'assigned cohorts'}, fixed

    ad_id, scope_id = comparison.get('control_ad_id'), comparison.get('scope_id')
    if ad_id not in ads or scope_id not in scopes or scopes[scope_id]['eligible'] != 1:
        raise ValueError('invalid proposed control or scope')
    if not any(d['ad_id'] == ad_id and d['scope_id'] == scope_id for d in deliveries.values()):
        raise ValueError('proposed control was never delivered in scope')
    control = catalog_attributes(ads[ad_id], scopes[scope_id])
    overrides = comparison.get('treatment_overrides')
    review = comparison.get('review_reason')
    if review:
        if review not in {'MODEL_UNAVAILABLE', 'MODEL_DRAFT_INVALID_AFTER_REPAIR'}:
            raise ValueError('unknown proposed-review reason')
        if (overrides != {} or comparison['varied'] != [] or
            comparison.get('named_element') is not None or comparison.get('source_quote') is not None or
            comparison['arms'] != [f'Control {ad_id}', f'Review required for treatment of {ad_id}'] or
            comparison.get('finding') != f'needs_review={review}; proposed treatment is unverified.' or
            comparison['decision_rule'] != f'needs_review={review}. No switching decision authorized pending a verified treatment.'):
            raise ValueError('review proposal claims unverified changes')
        return set(), set(), {'offer', 'audience', 'placement', 'dates', 'equal arm spend', 'CTA label', 'copy', 'media'}
    if not overrides or set(overrides) - CATALOG.keys():
        raise ValueError('missing or unknown proposed catalog changes')
    treatment = {**control, **overrides}
    varied = {key for key in control if control[key] != treatment[key]}
    choices = comparison['varied']
    if len(choices) != 1 or {PROPOSED_AXES.get(choices[0])} != varied:
        raise ValueError('proposed variable disagrees with catalog treatment')
    if len(comparison['arms']) != 2 or not all(
        re.search(r'(?<!\w)' + re.escape(ad_id) + r'(?!\w)', arm) for arm in comparison['arms']
    ):
        raise ValueError('proposed arms lack real control identity')
    if next(iter(overrides.values())) not in comparison['arms'][1]:
        raise ValueError('treatment text disagrees with catalog treatment')
    fixed = {'offer', 'audience', 'placement', 'dates', 'equal arm spend'}
    fixed.update(label for axis, label in (('CTA', 'CTA label'), ('copy', 'copy'), ('media', 'media')) if axis not in varied)
    return varied, set(choices), fixed

COLUMNS=['case_id','allocations_json','unallocated_budget_usd','decision_metrics_json','creative_recommendations_json','comparisons_json','evidence_refs_json','rationale']

def load_raw(root):
    result={}
    for name in ('ads','case_scopes','delivery_report','outcome_reports','secondary_reports','ad_limits','ab_tests','video_segment_metrics'):
        with sqlite3.connect((root/'dataset'/f'{name}.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            result[name]=pd.read_sql_query(f'SELECT * FROM {name}',db)
    return result

def records(df):return json.loads(df.to_json(orient='records'))

def recompute(r, raw, pool, deliveries, ad, sid, contribution, bookings):
    ids={d['delivery_id'] for d in pool}
    o=raw['outcome_reports'];o=o[o.delivery_id.isin(ids)&(o.reported_on<=r['as_of'])&(o.event==r['success_event'])&(o.stage=='outcome')].sort_values(['reported_on','report_id']).drop_duplicates('delivery_id',keep='last')
    s=raw['secondary_reports'];s=s[s.delivery_id.isin(ids)&(s.reported_on<=r['as_of'])&(s.metric==r['secondary_metric'])].sort_values(['reported_on','report_id']).drop_duplicates('delivery_id',keep='last')
    oo=records(o);ss=records(s);spend=sum(d['spend_usd'] for d in pool)
    oc=len(oo)==len(pool) and all(x['count'] is not None for x in oo)
    sc=len(ss)==len(pool) and all(x['numerator'] is not None and x['denominator'] is not None and x['denominator']>0 for x in ss)
    count=sum(int(x['count']) for x in oo) if oc else None
    value=None
    if count is not None:
        if r['objective']=='cost_per_outcome':value=spend/count if count else None
        elif r['objective']=='max_confirmed_outcomes':value=count
        elif full_reservation(r):
            term = bookings.get((ad,sid))
            if term and spend > 0:
                value=float(reservation_value(term, count, Decimal(str(round(spend, 2))), r['incentive_cost_usd']))
        elif ad in contribution:value=count*float(contribution[ad][0])-spend
        elif r['outcome_value_usd'].strip():value=count*(float(r['outcome_value_usd'])-float(r['incentive_cost_usd'] or 0))-spend
    rate=100*sum(x['numerator'] for x in ss)/sum(x['denominator'] for x in ss) if sc else None
    closed=sc and all((not x['settles_on'] or x['settles_on']<=r['as_of']) and date.fromisoformat(deliveries[x['delivery_id']]['delivery_date'])+timedelta(days=int(x['window_days']))<=date.fromisoformat(r['as_of']) for x in ss)
    meets=((rate<=float(r['secondary_limit_pct'])) if r['secondary_operator']=='<=' else (rate>=float(r['secondary_limit_pct']))) if closed else None
    outcome_closed = oc and all(not x['settles_on'] or x['settles_on'] <= r['as_of'] for x in oo)
    return value, rate, spend, count, closed, meets, outcome_closed, ss


def audit_finding(c, designs, r, raw, deliveries, contribution, bookings):
    expected = []
    grouped = defaultdict(dict)
    for design in designs[c['comparison_id']]:
        d = deliveries[design['delivery_id']]
        grouped[design['arm_id'], d['ad_id'], d['scope_id']][d['delivery_id']] = d
    for (arm, ad, sid), group in grouped.items():
        value, rate, spend, count, _, meets, _, ss = recompute(
            r, raw, list(group.values()), deliveries, ad, sid, contribution, bookings,
        )
        value = float(round(value, 2)) if value is not None else None
        rate = float(round(rate, 2)) if rate is not None else None
        n = sum(int(x['numerator']) for x in ss) if rate is not None else None
        den = sum(int(x['denominator']) for x in ss) if rate is not None else None
        unit = 'count' if r['objective'] == 'max_confirmed_outcomes' and count is not None else 'USD'
        expected.append((arm, ad, sid, f'{spend:.2f}', str(count), r['objective'], str(value), unit,
                         r['secondary_metric'], str(rate), str(n), str(den), str(meets)))
    actual = re.findall(
        r'(arm_\w+), (ad_\w+) at (scope_\w+): spend=([\d.]+) USD, qualifying outcomes=(\d+|None); '
        r'(\w+)=([\d.\-]+|None) (USD|count) \(\w+\); '
        r'(\w+)=([\d.\-]+|None) percent \((\d+|None)/(\d+|None)\) \(\w+\), '
        r'limit (?:<=|>=) [\d.]+, meets_limit=(True|False|None)\.',
        c.get('finding') or '',
    )
    return sorted(expected) == sorted(actual)


def citation_supported(source_id, detail, record):
    def integer(key):
        value = record[key]
        return None if value is None else int(value)
    if source_id.startswith('outcome-report_'):
        expected = f"{record['event']}: {integer('count')}; published {record['reported_on']}"
    elif source_id.startswith('secondary-report_'):
        expected = f"{record['metric']}: {integer('numerator')}/{integer('denominator')}; published {record['reported_on']}"
    elif source_id.startswith('delivery_'):
        expected = f"Delivery input: {record['spend_usd']} USD; {record['ad_id']} @ {record['scope_id']}"
    elif 'segment_start_ms' in record:
        expected = f"Original-video window {record['segment_start_ms']}–{record['segment_end_ms']} ms; decoded frame at window start"
    else:
        options = {
            'case_': {'Structured request objective, budget and cutoff'},
            'scope_': {'Eligibility and scope spending limit', 'Eligible placement for a proposed comparison'},
            'ad_': {'Catalog creative used as the control reference', 'Delivered control selected for a proposed comparison'},
            'ad-limit_': {'Published and effective ad/scope limit; structured fields only'},
            'ab-test_': {'Published test design with native arm identities'},
        }
        if 'Signed account finance terms' in (record.get('reason') or ''):
            return detail in options['ad-limit_'] | {'Signed contribution and full reservation price'}
        return any(source_id.startswith(prefix) and detail in claims for prefix, claims in options.items())
    return detail == expected


def audit_case(r,row,raw,details=None):
    r = dict(r, question=authorized_prefix(r['question']))
    if details is None:
        details = {'evidence_ids': [], 'metrics': [], 'checks': []}
    errors = []
    warnings = ['Independent semantic judgment was not run for this offline verdict.']
    if r['objective'] == 'net_value':
        warnings.append('Free-text economic completeness needs review for this net-value request.')
    if row['creative_recommendations_json']:
        warnings.append('Creative wording needs manual semantic review.')
    if any(c['status'] == 'proposed' and c.get('fits_deadline') is None for c in row['comparisons_json']):
        warnings.append('A proposed test has no computed deadline fit.')
    details['checks'].append('case scope and cutoff lookup, citation details, budget conservation')
    def check(ok,message):
        if not ok:errors.append(message)
    try:
        scopes={s['scope_id']:s for s in records(raw['case_scopes'][raw['case_scopes'].case_id==r['case_id']])}
        ads={a['ad_id']:a for a in records(raw['ads'][(raw['ads'].campaign_id==r['campaign_id']) & (raw['ads'].ad_source=='campaign')])}
        ds=raw['delivery_report'];ds=ds[ds.scope_id.isin(scopes)&ds.ad_id.isin(ads)&(ds.delivery_date<=r['as_of'])]
        deliveries={d['delivery_id']:d for d in records(ds)}
        lookup={r['case_id']:r,**scopes,**ads,**deliveries}
        allowed_comparisons={}
        designs=defaultdict(list)
        contribution=read_contributions(r['question'], r['as_of']) if r['objective']=='net_value' else {}
        for name,key in [('outcome_reports','report_id'),('secondary_reports','report_id'),('ad_limits','limit_id'),('video_segment_metrics','segment_report_id'),('ab_tests','comparison_id')]:
            frame=raw[name]
            mask=frame.scope_id.isin(scopes) if name=='ad_limits' else frame.delivery_id.isin(deliveries)
            frame=frame[mask & (frame.reported_on<=r['as_of'])]
            if name=='ad_limits':frame=frame[frame.effective_on<=r['as_of']]
            for rec in records(frame):
                lookup[rec[key]]=rec
                if name=='ab_tests':
                    allowed_comparisons.setdefault(rec['comparison_id'],set()).add(rec['arm_id'])
                    designs[rec['comparison_id']].append(rec)
        details['case_source_ids'] = sorted(lookup)
        bookings = reservation_terms(r, [record for record in lookup.values() if 'limit_id' in record])
        for ref in row['evidence_refs_json']:
            source_id = ref.get('source_id')
            check(source_id in lookup, 'Evidence: source absent/foreign/future ' + str(source_id))
            if source_id in lookup:
                supported = citation_supported(source_id, ref['detail'], lookup[source_id])
                check(supported, 'Evidence: citation detail disagrees with source ' + source_id)
                if supported:
                    details['evidence_ids'].append(source_id)
        bounds = routing_bounds(r)
        if bounds:
            best, worst, extra = bounds
            check(f'Routing audit: best case {best:g}%, worst case {worst:g}%; at most {max(0, extra)} additional misroutes' in row['rationale'],
                  'Decision: requested routing bounds omitted or incorrect')
        if full_reservation(r):
            check(len(row['allocations_json']) <= 1 and all(a['allocation_usd'] == float(r['budget_usd']) for a in row['allocations_json']),
                  'Decision: split or partial full reservation')
        by_scope=defaultdict(float);by_pair=defaultdict(float)
        for a in row['allocations_json']:
            ad=a['ad_variant_id'];sid=a['scope']['scope_id'];v=a['allocation_usd']
            check(isinstance(v,(int,float)) and v>0,'Decision: nonpositive allocation')
            check(ad in ads and sid in scopes,'Evidence: foreign allocation pair')
            check(sid in scopes and scopes[sid]['eligible']==1,'Decision: ineligible scope')
            check(any(d['ad_id']==ad and d['scope_id']==sid for d in deliveries.values()),'Evidence: undelivered allocation')
            by_scope[sid]+=v;by_pair[ad,sid]+=v
        check(abs(sum(by_scope.values())+float(row['unallocated_budget_usd'])-float(r['budget_usd']))<=.011,'Decision: budget conservation')
        check(row['unallocated_budget_usd']>=0,'Decision: negative unallocated')
        for sid,v in by_scope.items():check(scopes[sid]['max_spend_usd'] is not None and v<=scopes[sid]['max_spend_usd']+.011,'Decision: scope cap')
        metrics={(m['ad_variant_id'],m['scope']['scope_id']):m for m in row['decision_metrics_json']}
        check(len(metrics)==len(row['decision_metrics_json']),'Reasoning: duplicate metric pair')
        expected_pairs={(d['ad_id'],d['scope_id']) for d in deliveries.values() if scopes[d['scope_id']]['eligible']==1}
        check(set(metrics)==expected_pairs,'Evidence: metric-pair coverage')
        details['checks'].append('eligible pairs, report-window status, spend and outcome recomputation, funding limits')
        for pair,m in metrics.items():
            ad,sid=pair
            check(ad in ads and sid in scopes,'Evidence: foreign metric pair')
            pool=[d for d in deliveries.values() if (d['ad_id'],d['scope_id'])==pair]
            value, rate, spend, count, closed, meets, outcome_closed, _ = recompute(
                r, raw, pool, deliveries, ad, sid, contribution, bookings,
            )
            details['metrics'].append({'pair': f'{ad}@{sid}', 'spend_usd': round(spend, 2),
                                       'outcomes': count, 'primary': round(value, 2) if value is not None else None,
                                       'secondary_pct': round(rate, 2) if rate is not None else None,
                                       'secondary_meets_limit': meets})
            if not closed:
                warnings.append(f'{ad}@{sid}: secondary window is unresolved.')
            for actual,expected,label in [(m['primary']['value'],value,'primary'),(m['secondary']['value'],rate,'secondary'),(m.get('spend_usd'),spend,'spend'),(m.get('qualifying_outcomes'),count,'outcomes')]:
                check((actual is None and expected is None) or (actual is not None and expected is not None and abs(actual-round(expected,2))<=.011),'Reasoning: '+label+' recompute '+ad+'@'+sid)
            check(m['secondary'].get('meets_limit') is meets,'Reasoning: tri-state limit')
            check(m['secondary']['operator']==r['secondary_operator'] and m['secondary']['limit']==float(r['secondary_limit_pct']),'Reasoning: secondary contract')
            if m['secondary']['status']=='confirmed':check(bool(closed),'Reasoning: false secondary confirmation')
            if m['primary']['status']=='confirmed':check(outcome_closed,'Reasoning: false outcome confirmation')
            if pair in by_pair:
                check(meets is True and m['primary']['status']=='confirmed' and value is not None,'Decision: funded without confirmed metrics')
                limits=raw['ad_limits'];limits=limits[(limits.ad_id==ad)&(limits.scope_id==sid)&(limits.reported_on<=r['as_of'])&(limits.effective_on<=r['as_of'])].sort_values(['reported_on','limit_id'])
                if len(limits):
                    lim=records(limits.tail(1))[0]
                    if lim['max_spend_usd'] is not None:check(by_pair[pair]<=lim['max_spend_usd']+.011,'Decision: ad/scope cap')
                    if lim['remaining_capacity'] is not None:check(count is not None and count>0 and by_pair[pair]<=lim['remaining_capacity']*spend/count+.011,'Decision: capacity cap')
        for pair in by_pair:check(pair in metrics,'Evidence: funded pair lacks metric')
        causal_context = False
        multivariate = False
        if row['comparisons_json']:
            details['checks'].append('comparison identity, catalog changes, arm figures or proposed test costs')
        for c in row['comparisons_json']:
            if c.get('review_reason'):
                warnings.append(f"Proposed test {c.get('control_ad_id')}: {c['review_reason']}; treatment unverified, switching blocked.")
            try:
                changed, expected_varied, expected_fixed = comparison_attributes(c, designs, ads, scopes, deliveries)
            except (ValueError, KeyError) as exc:
                errors.append(f'Reasoning: comparison catalog verification: {exc}')
            else:
                check(set(c['varied']) == expected_varied and set(c['held_fixed']) == expected_fixed,
                      'Reasoning: varied or held_fixed disagrees with catalog')
                causal_context |= c['status'] == 'analyzed' and len(changed) == 1
                multivariate |= len(changed) > 1
                for text in (c.get('finding'), c.get('decision_rule')):
                    if text and CAUSAL_LANGUAGE.search(text):
                        check(c['status'] == 'analyzed' and len(changed) == 1,
                              'Reasoning: unsupported causal claim in comparison')

            if c['status']=='analyzed':check(c['comparison_id'] in allowed_comparisons and len(c['arms'])>=2 and set(c['arms'])==allowed_comparisons[c['comparison_id']],'Evidence: composite comparison-arm identity')
            if c['status']=='analyzed' and c['comparison_id'] in designs:
                check(audit_finding(c, designs, r, raw, deliveries, contribution, bookings),
                      'Reasoning: analyzed arm figures disagree with source records')
            if c['status']=='proposed':
                check(c['comparison_id'] is None and bool(c.get('decision_rule')),'Reasoning: proposed comparison schema')
                if c.get('estimated_cost_usd') is not None:
                    check(abs(c['available_for_test_usd']-row['unallocated_budget_usd'])<.011,'Reasoning: test budget basis')
                    check(c['fits_budget']==(c['estimated_cost_usd']<=c['available_for_test_usd']),'Reasoning: test fits_budget')
                    quoted_amounts = re.findall(r'\$([0-9,.]+)\s+(?:of media\s+)?per arm', r['question'], re.I)
                    setup_costs = re.findall(r'one-time\s+\$([0-9,.]+)\s+setup fee', r['question'], re.I)
                    if len(quoted_amounts) == 1:
                        per_arm = float(quoted_amounts[0].replace(',', ''))
                        fee = sum(float(amount.replace(',', '')) for amount in setup_costs)
                        check(abs(c['estimated_cost_usd'] - (2 * per_arm + fee)) < .01, 'Reasoning: priced test arithmetic')
        if CAUSAL_LANGUAGE.search(row['rationale']):
            check(causal_context and not multivariate, 'Reasoning: unsupported causal claim in rationale')
        for c in row['creative_recommendations_json']:
            check(c['ad_variant_id'] is None or c['ad_variant_id'] in ads,'Evidence: foreign creative ad')
            check(bool(c.get('reference')),'Reasoning: creative lacks reference')
            source_id = c.get('source_id')
            check(source_id in lookup, 'Evidence: creative source absent/foreign/future')
            check(source_id in {ref['source_id'] for ref in row['evidence_refs_json']},
                  'Evidence: creative source not cited')
            record = lookup.get(source_id, {})
            supports_ad = source_id == c['ad_variant_id'] or (
                'segment_report_id' in record and
                deliveries.get(record.get('delivery_id'), {}).get('ad_id') == c['ad_variant_id'])
            check(supports_ad, 'Evidence: creative source belongs to another ad')
            check(bool(c.get('reason')), 'Reasoning: creative lacks specific reason')
    except Exception as exc:errors.append('Evaluator exception: '+type(exc).__name__+': '+str(exc))
    return errors,warnings


def finalize_verdict(row, trace, calls, manifest, errors, warnings, evidence_ids):
    """A semantic PASS requires the exact row and a metered, bound response."""
    errors, warnings = list(errors), list(warnings)
    node = trace.get('semantic_judge')
    if node is not None and (not isinstance(node,dict) or (node.get('source') == 'model' and not isinstance(node.get('result'),dict))):
        errors.append('Evidence: malformed semantic judgment')
        return 'FAIL',errors,warnings
    if node and node.get('source') == 'model':
        result = node.get('result', {})
        digest = lambda value: hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        expected_model = manifest.get('judge_model')
        bulk = manifest.get('bulk_model')
        bound = (isinstance(expected_model,str) and isinstance(bulk,str)
                 and expected_model.split('/')[0] != bulk.split('/')[0]
                 and node.get('model') == expected_model and node.get('row_sha256') == digest(row)
                 and result.get('case_id') == row['case_id']
                 and result.get('verdict') in {'PASS','WARN','FAIL'}
                 and isinstance(result.get('reasons'),list) and bool(result['reasons'])
                 and all(isinstance(reason,str) and reason.strip() for reason in result['reasons'])
                 and isinstance(result.get('evidence_ids'),list) and bool(result['evidence_ids'])
                 and all(isinstance(source,str) and source in evidence_ids for source in result['evidence_ids']))
        matching = [call for call in calls if call.get('case_id') == row['case_id']
                    and call.get('stage') == 'semantic_judge' and call.get('model') == expected_model
                    and call.get('prompt_hash') == node.get('prompt_hash') and bool(call.get('prompt_hash'))
                    and call.get('parsed_response_sha256') == digest(result)
                    and call.get('error_type') is None and not call.get('cache_hit')
                    and isinstance(call.get('input_tokens'),int) and call['input_tokens'] > 0
                    and isinstance(call.get('output_tokens'),int) and call['output_tokens'] > 0]
        if not bound or not matching:
            errors.append('Evidence: semantic judgment is stale, foreign, unmetered or not bound to its response')
        else:
            semantic_only = {'Independent semantic judgment was not run for this offline verdict.',
                             'Free-text economic completeness needs review for this net-value request.',
                             'Creative wording needs manual semantic review.'}
            warnings = [reason for reason in warnings if reason not in semantic_only]
            if result['verdict'] == 'FAIL':
                errors.extend('Semantic judge: '+reason for reason in result['reasons'])
            elif result['verdict'] == 'WARN':
                warnings.extend('Semantic judge: '+reason for reason in result['reasons'])
    elif node:
        warnings.append('SEMANTIC_JUDGE_UNAVAILABLE_OR_INVALID')
    elif 'Independent semantic judgment was not run for this offline verdict.' not in warnings:
        warnings.append('Independent semantic judgment was not run for this offline verdict.')
    warnings.extend('Open review: '+reason for reason in trace.get('review_reasons',[]))
    if trace.get('needs_review') and not trace.get('review_reasons'):
        warnings.append('Open review: unspecified evidence gap in trace')
    warnings = list(dict.fromkeys(warnings))
    return ('FAIL' if errors else 'WARN' if warnings else 'PASS'), errors, warnings

def main():
    p=argparse.ArgumentParser();p.add_argument('--run-dir');p.add_argument('--stage',default='baseline');a=p.parse_args()
    run=Path(a.run_dir) if a.run_dir else ROOT/json.loads((ROOT/'code/runs/latest.json').read_text())['run_dir']
    manifest=json.loads((run/'manifest.json').read_text());output=ROOT/manifest['output']
    with (ROOT/manifest['requests']).open(newline='') as f:requests=list(csv.DictReader(f))
    with output.open(newline='') as f:reader=csv.DictReader(f);rows=list(reader);header=reader.fieldnames
    global_errors=[]
    if header!=COLUMNS:global_errors.append('File schema/order mismatch')
    if [r['case_id'] for r in requests]!=[r['case_id'] for r in rows]:global_errors.append('File row order/coverage mismatch')
    if len({r['case_id'] for r in rows})!=len(rows):global_errors.append('Duplicate case IDs')
    if hashlib.sha256(output.read_bytes()).hexdigest()!=manifest['output_sha256']:global_errors.append('Output differs from manifest')
    raw=load_raw(ROOT);verdicts=[]
    traces = {}
    call_counts = {}
    calls = []
    if manifest.get('provenance_version'):
        traces = {t['case_id']: t for t in map(json.loads, (run/'traces.jsonl').read_text().splitlines())}
        calls = list(map(json.loads, (run/'calls.jsonl').read_text().splitlines()))
        call_counts = metered_stages(calls)
        if sum(not call.get('cache_hit',False) for call in calls) != manifest['model_calls']:
            global_errors.append('Evidence: manifest model-call total differs from ledger')
    for i,r in enumerate(requests):
        errors=list(global_errors)
        details = {'evidence_ids': [], 'metrics': [], 'checks': ['CSV row identity, order and manifest hash']}
        row = {'case_id': r['case_id']}
        try:
            row=dict(rows[i])
            for key in COLUMNS:
                if key.endswith('_json'):
                    row[key]=json.loads(row[key]);assert isinstance(row[key],list)
            row['unallocated_budget_usd']=float(row['unallocated_budget_usd'])
            e,w=audit_case(r,row,raw,details);errors+=e
            if manifest.get('provenance_version'):
                details['checks'].append('per-object provenance linked to metered model stages')
                errors.extend(audit_provenance(row, traces.get(r['case_id'], {}), call_counts))
        except Exception as exc:errors.append('Schema/read failure '+str(exc));w=[]
        verdict,errors,w = finalize_verdict(row, traces.get(r['case_id'],{}), calls, manifest, errors, w, set(details.get('case_source_ids',details['evidence_ids'])))
        verdicts.append({'case_id':r['case_id'],'verdict':verdict,'errors':errors,'warnings':w,**details})
    (run/'verdicts.json').write_text(json.dumps(verdicts,indent=2)+'\n')
    lines = ['# VERDANT evaluation — offline evidence audit', '', f"Run: `{manifest['run_id']}`"]
    for verdict in verdicts:
        lines.extend([
            '', f"## {verdict['case_id']} — {verdict['verdict']}",
            '', '- Checks run: ' + '; '.join(verdict['checks']),
            '- Verified evidence IDs: ' + (', '.join(verdict['evidence_ids']) or 'none'),
            '- Recomputed metrics: `' + json.dumps(verdict['metrics'], separators=(',', ':')) + '`',
            '- WARN reasons: ' + ' '.join(dict.fromkeys(verdict['warnings'])),
        ])
        lines.extend('- FAIL: ' + error for error in verdict['errors'])
    lines.extend(['', '## Decision Delta', '', 'This offline run has no measured model-assisted delta.'])
    (ROOT/'code/evaluation/evaluation.md').write_text('\n'.join(lines)+'\n')
    fails=sum(v['verdict']=='FAIL' for v in verdicts)
    print(json.dumps({'cases':len(verdicts),'FAIL':fails,'WARN':sum(v['verdict']=='WARN' for v in verdicts),'PASS':sum(v['verdict']=='PASS' for v in verdicts),'stage':a.stage,'stage_accepted':False}))
    return 1 if fails else (2 if a.stage!='baseline' else 0)
if __name__=='__main__':raise SystemExit(main())
