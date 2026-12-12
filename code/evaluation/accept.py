"""Independent raw-data audit. Never imports agent modules. WARN is not acceptance."""
import argparse,csv,hashlib,json,re,sqlite3,sys
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
COLUMNS=['case_id','allocations_json','unallocated_budget_usd','decision_metrics_json','creative_recommendations_json','comparisons_json','evidence_refs_json','rationale']

def load_raw(root):
    result={}
    for name in ('ads','case_scopes','delivery_report','outcome_reports','secondary_reports','ad_limits','ab_tests','video_segment_metrics'):
        with sqlite3.connect((root/'dataset'/f'{name}.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            result[name]=pd.read_sql_query(f'SELECT * FROM {name}',db)
    return result

def records(df):return json.loads(df.to_json(orient='records'))

def audit_case(r,row,raw):
    errors=[];warnings=['Free-text contract, semantic creative grounding and independent model judgment remain unverified.']
    def check(ok,message):
        if not ok:errors.append(message)
    try:
        scopes={s['scope_id']:s for s in records(raw['case_scopes'][raw['case_scopes'].case_id==r['case_id']])}
        ads={a['ad_id']:a for a in records(raw['ads'][(raw['ads'].campaign_id==r['campaign_id']) & (raw['ads'].ad_source=='campaign')])}
        ds=raw['delivery_report'];ds=ds[ds.scope_id.isin(scopes)&ds.ad_id.isin(ads)&(ds.delivery_date<=r['as_of'])]
        deliveries={d['delivery_id']:d for d in records(ds)}
        lookup={r['case_id']:r,**scopes,**ads,**deliveries}
        allowed_comparisons={}
        for name,key in [('outcome_reports','report_id'),('secondary_reports','report_id'),('ad_limits','limit_id'),('video_segment_metrics','segment_report_id'),('ab_tests','comparison_id')]:
            frame=raw[name]
            mask=frame.scope_id.isin(scopes) if name=='ad_limits' else frame.delivery_id.isin(deliveries)
            frame=frame[mask & (frame.reported_on<=r['as_of'])]
            if name=='ad_limits':frame=frame[frame.effective_on<=r['as_of']]
            for rec in records(frame):
                lookup[rec[key]]=rec
                if name=='ab_tests':allowed_comparisons.setdefault(rec['comparison_id'],set()).add(rec['arm_id'])
        for ref in row['evidence_refs_json']:check(ref.get('source_id') in lookup,'Evidence: source absent/foreign/future '+str(ref.get('source_id')))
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
        for pair,m in metrics.items():
            ad,sid=pair
            check(ad in ads and sid in scopes,'Evidence: foreign metric pair')
            pool=[d for d in deliveries.values() if (d['ad_id'],d['scope_id'])==pair]
            ids={d['delivery_id'] for d in pool}
            o=raw['outcome_reports'];o=o[o.delivery_id.isin(ids)&(o.reported_on<=r['as_of'])&(o.event==r['success_event'])&(o.stage=='outcome')].sort_values(['reported_on','report_id']).drop_duplicates('delivery_id',keep='last')
            s=raw['secondary_reports'];s=s[s.delivery_id.isin(ids)&(s.reported_on<=r['as_of'])&(s.metric==r['secondary_metric'])].sort_values(['reported_on','report_id']).drop_duplicates('delivery_id',keep='last')
            oo=records(o);ss=records(s);spend=sum(d['spend_usd'] for d in pool)
            oc=len(oo)==len(pool) and all(x['count'] is not None for x in oo)
            sc=len(ss)==len(pool) and all(x['numerator'] is not None and x['denominator'] is not None and x['denominator']>0 for x in ss)
            count=sum(x['count'] for x in oo) if oc else None
            value=None
            if count is not None:
                if r['objective']=='cost_per_outcome':value=spend/count if count else None
                elif r['objective']=='max_confirmed_outcomes':value=count
                elif r['outcome_value_usd'].strip():value=count*(float(r['outcome_value_usd'])-float(r['incentive_cost_usd'] or 0))-spend
            rate=100*sum(x['numerator'] for x in ss)/sum(x['denominator'] for x in ss) if sc else None
            closed=sc and all((not x['settles_on'] or x['settles_on']<=r['as_of']) and date.fromisoformat(deliveries[x['delivery_id']]['delivery_date'])+timedelta(days=int(x['window_days']))<=date.fromisoformat(r['as_of']) for x in ss)
            meets=((rate<=float(r['secondary_limit_pct'])) if r['secondary_operator']=='<=' else (rate>=float(r['secondary_limit_pct']))) if closed else None
            for actual,expected,label in [(m['primary']['value'],value,'primary'),(m['secondary']['value'],rate,'secondary'),(m.get('spend_usd'),spend,'spend'),(m.get('qualifying_outcomes'),count,'outcomes')]:
                check((actual is None and expected is None) or (actual is not None and expected is not None and abs(actual-round(expected,2))<=.011),'Reasoning: '+label+' recompute '+ad+'@'+sid)
            check(m['secondary'].get('meets_limit') is meets,'Reasoning: tri-state limit')
            check(m['secondary']['operator']==r['secondary_operator'] and m['secondary']['limit']==float(r['secondary_limit_pct']),'Reasoning: secondary contract')
            if m['secondary']['status']=='confirmed':check(bool(closed),'Reasoning: false secondary confirmation')
            if m['primary']['status']=='confirmed':check(oc and all(not x['settles_on'] or x['settles_on']<=r['as_of'] for x in oo),'Reasoning: false outcome confirmation')
            if pair in by_pair:
                check(meets is True and m['primary']['status']=='confirmed' and value is not None,'Decision: funded without confirmed metrics')
                limits=raw['ad_limits'];limits=limits[(limits.ad_id==ad)&(limits.scope_id==sid)&(limits.reported_on<=r['as_of'])&(limits.effective_on<=r['as_of'])].sort_values(['reported_on','limit_id'])
                if len(limits):
                    lim=records(limits.tail(1))[0]
                    if lim['max_spend_usd'] is not None:check(by_pair[pair]<=lim['max_spend_usd']+.011,'Decision: ad/scope cap')
                    if lim['remaining_capacity'] is not None:check(count is not None and count>0 and by_pair[pair]<=lim['remaining_capacity']*spend/count+.011,'Decision: capacity cap')
        for pair in by_pair:check(pair in metrics,'Evidence: funded pair lacks metric')
        for c in row['comparisons_json']:
            if c['status']=='analyzed':check(c['comparison_id'] in allowed_comparisons and len(c['arms'])>=2 and set(c['arms'])==allowed_comparisons[c['comparison_id']],'Evidence: composite comparison-arm identity')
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
        for c in row['creative_recommendations_json']:
            check(c['ad_variant_id'] is None or c['ad_variant_id'] in ads,'Evidence: foreign creative ad')
            check(bool(c.get('reference')),'Reasoning: creative lacks reference')
    except Exception as exc:errors.append('Evaluator exception: '+type(exc).__name__+': '+str(exc))
    return errors,warnings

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
    for i,r in enumerate(requests):
        errors=list(global_errors)
        try:
            row=dict(rows[i])
            for key in COLUMNS:
                if key.endswith('_json'):
                    row[key]=json.loads(row[key]);assert isinstance(row[key],list)
            row['unallocated_budget_usd']=float(row['unallocated_budget_usd'])
            e,w=audit_case(r,row,raw);errors+=e
        except Exception as exc:errors.append('Schema/read failure '+str(exc));w=[]
        verdicts.append({'case_id':r['case_id'],'verdict':'FAIL' if errors else 'WARN','errors':errors,'warnings':w})
    (run/'verdicts.json').write_text(json.dumps(verdicts,indent=2)+'\n')
    lines=['# VERDANT evaluation — provisional offline baseline','',f"Run: `{manifest['run_id']}`",'', 'No full-stage ACCEPT: all non-failing cases are WARN because model-assisted requirements remain unverified.','', '| Case | Verdict | Evidence | Reasoning | Decision |','|---|---|---|---|---|']
    for v in verdicts:
        groups=[]
        for prefix in ('Evidence','Reasoning','Decision'):
            group=[e.replace('|','/') for e in v['errors'] if e.startswith(prefix)]
            groups.append('; '.join(group) if group else 'Implemented checks found no violation; semantic completeness unverified')
        other=[e for e in v['errors'] if not e.startswith(('Evidence','Reasoning','Decision'))]
        if other:groups[0]+='; '+'; '.join(other)
        lines.append('| '+v['case_id']+' | '+v['verdict']+' | '+' | '.join(groups)+' |')
    lines+=['','## Decision Delta','No model-assisted delta measured: no Contract reader, resolver or anomaly model ran.','', '## Failure taxonomy','Raw errors are stored in the run verdicts.json. WARN covers unresolved request semantics, creative interpretation, media, test pricing/deadlines and independent model judgment.','', '## Bugs found and fixes','The checkout runtime rejected read-only ATTACH paths until URI handling was enabled. A/B findings now use recorded arm deliveries, and priced test estimates are checked separately from rollout budget.','', '## Coverage exclusions','No full mutation suite, blind gold, calibrated different-family judge, LLM ablation, hindsight or full acceptance gates. Do not interpret no detected hard violation as truth or completion.']
    (ROOT/'code/evaluation/evaluation.md').write_text('\n'.join(lines)+'\n')
    fails=sum(v['verdict']=='FAIL' for v in verdicts)
    print(json.dumps({'cases':len(verdicts),'FAIL':fails,'WARN':len(verdicts)-fails,'PASS':0,'stage':a.stage,'stage_accepted':False}))
    return 1 if fails else (2 if a.stage!='baseline' else 0)
if __name__=='__main__':raise SystemExit(main())
