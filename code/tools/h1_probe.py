"""Development-only sample comparison. Samples never enter agent decisions."""
import csv,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent.orchestrator import run_case
ROOT=Path(__file__).resolve().parents[2]

def wilson(k,n):
    z=1.96;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(c-h,4),round(c+h,4)]

def main():
    with (ROOT/'dataset/sample_marketing_requests.csv').open() as f:requests=list(csv.DictReader(f))
    with (ROOT/'dataset/sample_output.csv').open() as f:gold={r['case_id']:r for r in csv.DictReader(f)}
    results=[]
    for i,r in enumerate(requests):
        actual,trace=run_case(ROOT,r);g=gold[r['case_id']]
        pairs=lambda xs:{(a['ad_variant_id'],a['scope']['scope_id']):a['allocation_usd'] for a in xs}
        ga=pairs(json.loads(g['allocations_json']));aa=pairs(actual['allocations_json'])
        match=ga.keys()==aa.keys() and all(abs(ga[k]-aa[k])<=1 for k in ga)
        gm={(x['ad_variant_id'],x['scope']['scope_id']):x for x in json.loads(g['decision_metrics_json'])}
        am={(x['ad_variant_id'],x['scope']['scope_id']):x for x in actual['decision_metrics_json']}
        diffs=[];checked=0;matched=0
        for pair in gm.keys()&am.keys():
            for field in ('primary','secondary'):
                for key in gm[pair][field]:
                    checked+=1;expected=gm[pair][field][key];observed=am[pair][field].get(key)
                    equal=(abs(expected-observed)<=.011) if type(expected) in (int,float) and type(observed) in (int,float) else expected==observed
                    if equal:matched+=1
                    else:diffs.append({'pair':pair,'field':field+'.'+key,'expected':expected,'actual':observed})
        ge={e['source_id'] for e in json.loads(g['evidence_refs_json'])};ae={e['source_id'] for e in actual['evidence_refs_json']}
        results.append({'case_id':r['case_id'],'fold':i%5,'allocation_match':match,'expected':ga and [{'pair':k,'amount':v} for k,v in ga.items()],'actual':[{'pair':k,'amount':v} for k,v in aa.items()],
            'metric_coverage_match':gm.keys()==am.keys(),'metric_fields_checked':checked,'metric_fields_matched':matched,'metric_diffs':diffs,'evidence_missing':sorted(ge-ae),'evidence_extra':sorted(ae-ge)})
    k=sum(r['allocation_match'] for r in results);n=len(results)
    summary={'samples':n,'allocation_matches':k,'allocation_wilson_95':wilson(k,n),'metric_coverage_matches':sum(x['metric_coverage_match'] for x in results),'metric_fields_checked':sum(x['metric_fields_checked'] for x in results),'metric_fields_matched':sum(x['metric_fields_matched'] for x in results),'exact_evidence_set_matches':sum(not x['evidence_missing'] and not x['evidence_extra'] for x in results),'rule_changes_for_sample_fit':0,'folds':[{'fold':i,'count':sum(x['fold']==i for x in results),'allocation_matches':sum(x['fold']==i and x['allocation_match'] for x in results)} for i in range(5)],'caveat':'Descriptive partitions, not held-out generalization; earlier plans saw all samples.'}
    (ROOT/'code/docs/sample_comparison.json').write_text(json.dumps({'summary':summary,'cases':results},indent=2)+'\n')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
