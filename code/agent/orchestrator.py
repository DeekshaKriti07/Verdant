from agent.governor import BudgetPause
import asyncio
import hashlib
import json
import os
from dataclasses import asdict
from pathlib import Path
from request_rules import authorized_prefix
from agent.prompt_files import prompt_text
from .capsule import Capsule
from .briefs import read_briefs
from .ledger import Ledger
from .metrics import compute
from .solver import solve
from .schemas import OutputRow
from .contract import read_contract
from .contract_assist import compare_contract, contract_evidence
from .routing import terms_matter
from .authority import forbidden
from .studio.comparisons import comparisons
from .studio.creative import creative
from .narrator import narrate
from .studio.proposals import proposal

def run_case(root:Path,r:dict,client=None):
    if os.environ.get('VERDANT_FORCE_DETERMINISTIC') == '1':
        client = None
    injections = forbidden(r['question'])
    r = dict(r, question=authorized_prefix(r['question']))
    with Capsule(root,r) as cap:
        ledger=Ledger();ledger.cite(r['case_id'],'Structured request objective, budget and cutoff')
        contract = read_contract(r)
        metrics=compute(cap,ledger,contract)
        allocations,left,holds,flips=solve(cap,metrics,ledger)
        brief = read_briefs(root / 'dataset/campaign_briefs').get(r['campaign_id'])
        contract_review = None
        # Read terms with the model only where free text can change the money.
        if client is not None and terms_matter(r, contract_evidence(cap, brief)[0]):
            reviewed = asyncio.run(compare_contract(client, cap, brief))
            contract_review = asdict(reviewed)
            contract_review['differences'] = reviewed.differences()
            # A failed call is flagged for review; only a real disagreement holds money.
            if reviewed.status == 'unavailable':
                client.append_record(client.ledger.with_name('review_queue.jsonl'), {
                    'case_id': r['case_id'], **contract_review, 'plan': 'keep_rule_based_plan',
                })
            if reviewed.status == 'disagree':
                client.append_record(client.ledger.with_name('review_queue.jsonl'), {
                    'case_id': r['case_id'], **contract_review, 'plan': 'hold_all_rollout_budget',
                })
                allocations = []
                left = float(r['budget_usd'])
                holds = [{'ad_id': m.ad_variant_id, 'scope_id': m.scope.scope_id, 'reason': 'REVIEW_PENDING'} for m in metrics]
                flips = []
        if brief:
            injections.extend(forbidden(brief[1]))
        for ad in cap.rows('ads'):injections.extend(forbidden(ad.get('ad_copy')))
        for limit in cap.rows('ad_limits'):injections.extend(forbidden(limit.get('reason')))
        comps=comparisons(cap,allocations,ledger,contract)
        comparison_sources = ['deterministic'] * len(comps)
        model_trace = {}
        proposed = proposal(cap, allocations, left, ledger, client, brief[1] if brief else None, model_trace)
        if proposed:
            comps.append(proposed)
            comparison_sources.append('model' if model_trace.get('status') == 'selected' else 'template_fallback')
        creative_sources = []
        creatives, media = creative(root, cap, allocations, ledger, client, creative_sources)
        rationale = narrate(r, cap.rows('case_scopes'), metrics, allocations, left, holds, injections)
        narration_trace = {'source': 'template_fallback', 'reason': 'deterministic_mode'}

        review_reasons = []
        for hold in holds:
            if hold['reason'] in {'EVIDENCE_GAP', 'LIMIT_UNESTABLISHED', 'REVIEW_PENDING'}:
                review_reasons.append(hold['reason'] + ':' + hold['ad_id'] + '@' + hold['scope_id'])
        if contract_review and contract_review['status'] == 'disagree':
            review_reasons.append('READER_CONFLICT')
        elif contract_review and contract_review['status'] == 'unavailable':
            review_reasons.append('CONTRACT_MODEL_UNAVAILABLE')
        if proposed and proposed.get('review_reason'):
            review_reasons.append('PROPOSAL_' + proposed['review_reason'])
        if creative_sources and 'template_fallback' in creative_sources:
            review_reasons.append('CREATIVE_MODEL_UNAVAILABLE')
        if isinstance(media,dict) and any(asset.get('verification')=='needs_human_review' for card in media.values() for asset in card):
            review_reasons.append('CREATIVE_OBSERVATION_UNVERIFIED')
        if review_reasons:
            rationale = '[needs_review=true] ' + rationale
        row=OutputRow(case_id=r['case_id'],allocations_json=allocations,unallocated_budget_usd=left,
            decision_metrics_json=metrics,creative_recommendations_json=creatives,comparisons_json=comps,
            evidence_refs_json=ledger.evidence(),rationale=rationale).model_dump(exclude_none=False)
        # Valid scope and ad ownership is checked before a row leaves the capsule.
        valid_ads={a['ad_id'] for a in cap.rows('ads')};valid_scopes={s['scope_id'] for s in cap.rows('case_scopes')}
        for field in ('allocations_json','decision_metrics_json'):
            for item in row[field]:
                if item['ad_variant_id'] not in valid_ads or item['scope']['scope_id'] not in valid_scopes:raise ValueError('foreign case pair')
        trace={'case_id':r['case_id'],'needs_review':bool(review_reasons),'review_reasons':review_reasons,'mode':'model-assisted' if contract_review or model_trace.get('status')=='selected' or 'model' in creative_sources else 'deterministic-only','contract':contract.model_dump(),
            'contract_review':contract_review,'model_test_design':model_trace,'brief':brief[0] if brief else None,'media':media,'comparison_recipes':ledger.comparison_recipes,'excluded_rows':cap.excluded,'recipes':ledger.recipes,'holds':holds,'flip_points':flips,
            'forbidden_overrides':injections,'limitations':['free text not adjudicated','media content not semantically interpreted','test design only covers supported request language','no model judge']}
        trace['provenance'] = {}
        for field, objects, sources, stage in (
            ('comparisons_json', row['comparisons_json'], comparison_sources, 'test_design'),
            ('creative_recommendations_json', row['creative_recommendations_json'], creative_sources, 'creative'),
        ):
            trace['provenance'][field] = [
                {'source': source, 'stage': stage if source == 'model' else None,
                 'sha256': hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()}
                for obj, source in zip(objects, sources, strict=True)
            ]
        trace['narration'] = narration_trace
        return row,trace
