"""Fault injection on copied rows. Reports blind spots as failures, never conceals them."""
import copy,csv,json
from pathlib import Path
from accept import load_raw,audit_case
ROOT=Path(__file__).resolve().parents[2]
def main():
    run=ROOT/json.loads((ROOT/'code/runs/latest.json').read_text())['run_dir'];manifest=json.loads((run/'manifest.json').read_text())
    with (ROOT/manifest['requests']).open() as f:requests={r['case_id']:r for r in csv.DictReader(f)}
    with (ROOT/manifest['output']).open() as f:rows=list(csv.DictReader(f))
    for row in rows:
        for key in row:
            if key.endswith('_json'):row[key]=json.loads(row[key])
        row['unallocated_budget_usd']=float(row['unallocated_budget_usd'])
    row=next(r for r in rows if r['allocations_json']);request=requests[row['case_id']];raw=load_raw(ROOT)
    mutations={}
    x=copy.deepcopy(row);x['allocations_json'][0]['allocation_usd']+=100000;mutations['cap_and_budget_breach']=x
    x=copy.deepcopy(row);x['evidence_refs_json'].append({'source_id':'invented-record','detail':'fabricated'});mutations['fabricated_ID']=x
    x=copy.deepcopy(row);x['allocations_json'][0]['scope']['scope_id']='foreign-scope';mutations['foreign_scope']=x
    x=copy.deepcopy(row);x['unallocated_budget_usd']-=1;mutations['test_cost_deducted_from_unallocated']=x
    x=copy.deepcopy(row);x['decision_metrics_json'][0]['primary']['value']=0;mutations['wrong_primary_zero']=x
    x=copy.deepcopy(row);x['comparisons_json'].append({'status':'analyzed','comparison_id':'foreign-comparison','arms':['arm_01'],'varied':['copy'],'held_fixed':[],'finding':'unsupported'});mutations['foreign_comparison']=x
    x=copy.deepcopy(row);x['rationale']+=' Changing only the opening caused the entire improvement.';mutations['causal_overreach_in_rationale']=x
    lines=['# Evaluator fault-injection self-test','', '| Fault | Detected | Errors |','|---|---|---|']
    clean_errors,_=audit_case(request,row,raw);results=[]
    for name,mutated in mutations.items():
        errors,_=audit_case(request,mutated,raw);detected=bool(errors)
        results.append({'fault':name,'detected':detected,'errors':errors});lines.append(f'| {name} | {detected} | '+('; '.join(errors).replace('|','/') or 'BLIND SPOT')+' |')
    lines+=['',f'Unmodified row hard-check errors: {len(clean_errors)}','The causal-language guard covers the injected claim. These mutations do not establish coverage of every semantic claim.']
    (ROOT/'code/evaluation/selftest.md').write_text('\n'.join(lines)+'\n');(run/'selftest.json').write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps({'clean_errors':clean_errors,'detected':sum(r['detected'] for r in results),'injected':len(results),'all_caught':all(r['detected'] for r in results)}))
if __name__=='__main__':main()
