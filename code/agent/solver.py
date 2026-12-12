"""Greedy baseline; only code computes money. Limits are pair-specific."""
from decimal import Decimal,ROUND_DOWN
from .metrics import latest
from request_rules import full_reservation

D=lambda x:Decimal(str(x))
CENT=Decimal('.01')

def solve(cap,metrics,ledger):
    r=cap.request;remaining=D(r['budget_usd']);scopes={s['scope_id']:s for s in cap.rows('case_scopes')}
    limits=latest(cap.rows('ad_limits'),lambda x:(x['ad_id'],x['scope_id']))
    recipes={(x['ad_id'],x['scope_id']):x for x in ledger.recipes}
    all_or_none = full_reservation(r)
    holds=[];allocations=[];used={};flips=[]
    def rank(m):
        rec=recipes[m.ad_variant_id,m.scope.scope_id];n=rec['outcomes'];spend=D(rec['spend_usd'])
        if m.primary.value is None or not n or spend<=0:return Decimal('Infinity')
        if r['objective']=='max_confirmed_outcomes':return -D(n)
        if all_or_none:return -D(m.primary.value)
        if r['objective']=='net_value':return -D(m.primary.value)/spend
        return spend/D(n)
    for m in sorted(metrics,key=rank):
        pair=m.ad_variant_id,m.scope.scope_id;scope=scopes[pair[1]];limit=limits.get(pair)
        rec=recipes[pair];reason=None
        if m.secondary.meets_limit is False:reason='LIMIT_VIOLATED'
        elif m.secondary.meets_limit is None:reason='LIMIT_UNESTABLISHED'
        elif m.primary.status!='confirmed' or m.primary.value is None:reason='EVIDENCE_GAP'
        elif rec['gaps']:reason='EVIDENCE_GAP'
        elif r['objective']=='net_value' and m.primary.value<=0:reason='REVIEW_PENDING'
        elif scope['max_spend_usd'] is None:reason='REVIEW_PENDING'
        elif not rec['outcomes'] or rec['spend_usd']<=0:reason='MIN_SAMPLE'
        if limit:ledger.cite(limit['limit_id'],'Published and effective ad/scope limit; structured fields only')
        if reason is None:
            scope_remaining=D(scope['max_spend_usd'])-used.get(pair[1],D(0))
            bounds=[remaining,scope_remaining]
            if limit and limit['max_spend_usd'] is not None:bounds.append(D(limit['max_spend_usd']))
            if limit and limit['remaining_capacity'] is not None:bounds.append(D(limit['remaining_capacity'])*D(rec['spend_usd'])/D(rec['outcomes']))
            amount=max(D(0),min(bounds)).quantize(CENT,rounding=ROUND_DOWN)
            if all_or_none and amount != D(r['budget_usd']):
                amount = Decimal(0)
            if amount>0:
                allocations.append({'ad_variant_id':pair[0],'scope':{'scope_id':pair[1]},'allocation_usd':float(amount)})
                remaining-=amount;used[pair[1]]=used.get(pair[1],D(0))+amount
                flips.append({'ad_id':pair[0],'scope_id':pair[1],'current_allocation_usd':float(amount),'zero_spend_cap_usd':0})
                continue
            reason='BUDGET_EXHAUSTED' if remaining<=0 else 'CAP_BOUND'
        holds.append({'ad_id':pair[0],'scope_id':pair[1],'reason':reason})
    return allocations,float(remaining),holds,flips
