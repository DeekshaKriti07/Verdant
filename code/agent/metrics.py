from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from .schemas import DecisionMetric,Scope,Metric,Secondary
from .ledger import Recipe
from request_rules import full_reservation, reservation_terms, reservation_value

def latest(rows,key):
    result={}
    for row in rows:
        k=key(row)
        if k not in result or (row['reported_on'],row.get('report_id',row.get('limit_id',''))) > (result[k]['reported_on'],result[k].get('report_id',result[k].get('limit_id',''))):result[k]=row
    return result

def settled(row,cutoff):return row.get('settles_on') is None or row['settles_on']<=cutoff

def compute(cap,ledger,contract=None):
    contribution = {o.field.removeprefix('net_contribution_per_unit.'): Decimal(o.value)
                    for o in contract.overrides} if contract else {}
    r=cap.request;cutoff=r['as_of'];ads={a['ad_id']:a for a in cap.rows('ads')}
    scopes={s['scope_id']:s for s in cap.rows('case_scopes')}
    outcomes=latest([o for o in cap.rows('outcome_reports') if o['event']==r['success_event'] and o['stage']=='outcome'],lambda o:o['delivery_id'])
    secondary=latest([s for s in cap.rows('secondary_reports') if s['metric']==r['secondary_metric']],lambda s:s['delivery_id'])
    reservations = reservation_terms(r, cap.rows('ad_limits'))
    groups=defaultdict(list)
    for d in cap.rows('delivery_report'):
        if d['ad_id'] in ads and scopes[d['scope_id']]['eligible']==1:groups[d['ad_id'],d['scope_id']].append(d)
    metrics=[]
    for (ad_id,scope_id),deliveries in groups.items():
        os=[outcomes.get(d['delivery_id']) for d in deliveries]
        ss=[secondary.get(d['delivery_id']) for d in deliveries]
        gaps=[]
        complete_out=all(o and o['count'] is not None for o in os)
        out_closed=complete_out and all(settled(o,cutoff) for o in os)
        complete_sec=all(s and s['numerator'] is not None and s['denominator'] is not None and s['denominator']>0 for s in ss)
        sec_closed=complete_sec and all(settled(s,cutoff) and date.fromisoformat(d['delivery_date'])+timedelta(days=s['window_days'])<=date.fromisoformat(cutoff) for d,s in zip(deliveries,ss))
        if not complete_out or not complete_sec:gaps.append('missing report or value')
        if not out_closed or not sec_closed:gaps.append('unsettled observation window')
        spend=sum(Decimal(str(d['spend_usd'])) for d in deliveries)
        count=sum(o['count'] for o in os) if complete_out else None
        n=sum(s['numerator'] for s in ss) if complete_sec else None
        den=sum(s['denominator'] for s in ss) if complete_sec else None
        value=None;unit='USD';name=r['objective']
        booking = reservations.get((ad_id, scope_id))
        if booking:
            ledger.cite(booking[2], 'Signed contribution and full reservation price')
        if count is not None:
            if name=='cost_per_outcome':value=float(spend/count) if count>0 else None
            elif name=='max_confirmed_outcomes':value=count;unit='count'
            elif full_reservation(r):
                if booking and spend > 0:
                    value = float(reservation_value(booking, count, spend, r['incentive_cost_usd']))
                else:
                    gaps.append('signed reservation terms unavailable')
            elif name=='net_value' and ad_id in contribution:
                value=float(Decimal(count)*contribution[ad_id]-spend)
            elif name=='net_value' and r['outcome_value_usd'].strip():
                value=float(Decimal(count)*(Decimal(r['outcome_value_usd'])-Decimal(r['incentive_cost_usd'] or '0'))-spend)
            else:gaps.append('contract value terms unresolved')
        pstatus=('confirmed' if out_closed else 'partial_window') if value is not None else ('pending' if not complete_out and any(o and o.get('settles_on') for o in os) else 'unavailable')
        rate=100*n/den if complete_sec else None
        sstatus=('confirmed' if sec_closed else 'partial_window') if rate is not None else ('pending' if any(s and (s['numerator'] is None or not settled(s,cutoff)) for s in ss) else 'unavailable')
        limit=float(r['secondary_limit_pct']);op=r['secondary_operator']
        meets=((rate<=limit) if op=='<=' else (rate>=limit)) if sec_closed else None
        # Never scale from a pending or unavailable primary result.
        metric=DecisionMetric(ad_variant_id=ad_id,scope=Scope(scope_id=scope_id),spend_usd=float(spend),qualifying_outcomes=count,
            primary=Metric(name=name,value=round(value,2) if value is not None else None,unit=unit,status=pstatus),
            secondary=Secondary(numerator=n,denominator=den,name=r['secondary_metric'],value=round(rate,2) if rate is not None else None,unit='percent',status=sstatus,operator=op,limit=limit,meets_limit=meets))
        recipe=Recipe(ad_id=ad_id,scope_id=scope_id,deliveries=[d['delivery_id'] for d in deliveries],outcome_reports=[o['report_id'] for o in os if o],secondary_reports=[s['report_id'] for s in ss if s],spend_usd=float(spend),outcomes=count,numerator=n,denominator=den,
            formulas={'cost_per_outcome':'sum(spend) / sum(outcome_count)','secondary':'100 * sum(numerator) / sum(denominator)','net_value':('floor(reservation_price * historical_outcomes / historical_spend) * (contribution - incentive) - reservation_price' if booking else 'sum(outcome_count) * signed_net_contribution_per_unit - sum(spend)'
                         if ad_id in contribution else 'sum(outcome_count) * (outcome_value - incentive_cost) - sum(spend)')},gaps=gaps)
        ledger.recipes.append(recipe.model_dump())
        for d in deliveries:ledger.cite(d['delivery_id'],'Delivery input: '+str(d['spend_usd'])+' USD; '+d['ad_id']+' @ '+scope_id)
        for o in os:
            if o:ledger.cite(o['report_id'],f"{o['event']}: {o['count']}; published {o['reported_on']}")
        for s in ss:
            if s:ledger.cite(s['report_id'],f"{s['metric']}: {s['numerator']}/{s['denominator']}; published {s['reported_on']}")
        ledger.cite(scope_id,'Eligibility and scope spending limit')
        metrics.append(metric)
    return metrics
