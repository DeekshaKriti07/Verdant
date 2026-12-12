from pathlib import Path
from request_rules import authorized_prefix
from .capsule import Capsule
from .briefs import read_briefs
from .ledger import Ledger
from .metrics import compute
from .solver import solve
from .schemas import OutputRow
from .contract import read_contract
from .authority import forbidden
from .studio.comparisons import comparisons
from .studio.creative import creative
from .narrator import narrate
from .studio.proposals import proposal

def run_case(root:Path,r:dict,client=None):
    injections = forbidden(r['question'])
    r = dict(r, question=authorized_prefix(r['question']))
    with Capsule(root,r) as cap:
        ledger=Ledger();ledger.cite(r['case_id'],'Structured request objective, budget and cutoff')
        contract = read_contract(r)
        metrics=compute(cap,ledger,contract)
        allocations,left,holds,flips=solve(cap,metrics,ledger)
        brief = read_briefs(root / 'dataset/campaign_briefs').get(r['campaign_id'])
        if brief:
            injections.extend(forbidden(brief[1]))
        for ad in cap.rows('ads'):injections.extend(forbidden(ad.get('ad_copy')))
        for limit in cap.rows('ad_limits'):injections.extend(forbidden(limit.get('reason')))
        comps=comparisons(cap,allocations,ledger,contract)
        model_trace = {}
        proposed = proposal(cap, allocations, left, ledger, client, brief[1] if brief else None, model_trace)
        if proposed:
            comps.append(proposed)
        creatives, media = creative(root, cap, allocations, ledger)
        row=OutputRow(case_id=r['case_id'],allocations_json=allocations,unallocated_budget_usd=left,
            decision_metrics_json=metrics,creative_recommendations_json=creatives,comparisons_json=comps,
            evidence_refs_json=ledger.evidence(),rationale=narrate(r,cap.rows('case_scopes'),metrics,allocations,left,holds,injections)).model_dump(exclude_none=False)
        # Valid scope and ad ownership is checked before a row leaves the capsule.
        valid_ads={a['ad_id'] for a in cap.rows('ads')};valid_scopes={s['scope_id'] for s in cap.rows('case_scopes')}
        for field in ('allocations_json','decision_metrics_json'):
            for item in row[field]:
                if item['ad_variant_id'] not in valid_ads or item['scope']['scope_id'] not in valid_scopes:raise ValueError('foreign case pair')
        trace={'case_id':r['case_id'],'needs_review':True,'mode':'model-assisted' if model_trace.get('status') == 'selected' else 'deterministic-only','contract':contract.model_dump(),
            'model_test_design':model_trace,'brief':brief[0] if brief else None,'media':media,'comparison_recipes':ledger.comparison_recipes,'excluded_rows':cap.excluded,'recipes':ledger.recipes,'holds':holds,'flip_points':flips,
            'forbidden_overrides':injections,'limitations':['free text not adjudicated','media content not semantically interpreted','test design only covers supported request language','no model judge']}
        return row,trace
