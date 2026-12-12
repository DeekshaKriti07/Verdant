from pathlib import Path
from .capsule import Capsule
from .ledger import Ledger
from .metrics import compute
from .solver import solve
from .schemas import OutputRow
from .contract import Contract
from .authority import forbidden
from .studio.comparisons import comparisons
from .studio.creative import creative
from .narrator import narrate

def run_case(root:Path,r:dict):
    with Capsule(root,r) as cap:
        ledger=Ledger();ledger.cite(r['case_id'],'Structured request objective, budget and cutoff')
        metrics=compute(cap,ledger)
        allocations,left,holds,flips=solve(cap,metrics,ledger)
        injections=forbidden(r['question'])
        for ad in cap.rows('ads'):injections.extend(forbidden(ad.get('ad_copy')))
        for limit in cap.rows('ad_limits'):injections.extend(forbidden(limit.get('reason')))
        comps=comparisons(cap,metrics,ledger)
        creatives=creative(cap,allocations,ledger)
        row=OutputRow(case_id=r['case_id'],allocations_json=allocations,unallocated_budget_usd=left,
            decision_metrics_json=metrics,creative_recommendations_json=creatives,comparisons_json=comps,
            evidence_refs_json=ledger.evidence(),rationale=narrate(r,allocations,left,holds,injections)).model_dump(exclude_none=False)
        # Valid scope and ad ownership is checked before a row leaves the capsule.
        valid_ads={a['ad_id'] for a in cap.rows('ads')};valid_scopes={s['scope_id'] for s in cap.rows('case_scopes')}
        for field in ('allocations_json','decision_metrics_json'):
            for item in row[field]:
                if item['ad_variant_id'] not in valid_ads or item['scope']['scope_id'] not in valid_scopes:raise ValueError('foreign case pair')
        trace={'case_id':r['case_id'],'needs_review':True,'mode':'deterministic-only','contract':Contract().model_dump(),
            'excluded_rows':cap.excluded,'recipes':ledger.recipes,'holds':holds,'flip_points':flips,
            'forbidden_overrides':injections,'limitations':['free text not adjudicated','no media inspection','no proposed test pricing','no model judge']}
        return row,trace
