"""Recorded comparisons: full-ad descriptive findings, no causal attribution."""
from collections import defaultdict

def comparisons(cap,metrics,ledger):
    by_id={d['delivery_id']:d for d in cap.rows('delivery_report')}
    mm={(m.ad_variant_id,m.scope.scope_id):m for m in metrics}
    tests=defaultdict(list)
    for row in cap.rows('ab_tests'):tests[row['comparison_id']].append(row)
    result=[]
    ads={a['ad_id']:a for a in cap.rows('ads')}
    for cid,rows in tests.items():
        arms=defaultdict(list)
        for row in rows:arms[row['arm_id']].append(row)
        if len(arms)<2:continue
        findings=[];arm_ads=[];valid=True
        for aid,arows in arms.items():
            ds=[by_id[a['delivery_id']] for a in arows]
            pairs={(d['ad_id'],d['scope_id']) for d in ds}
            # No claim if the metric pool includes deliveries outside the recorded arm.
            for pair in pairs:
                all_ids={d['delivery_id'] for d in by_id.values() if (d['ad_id'],d['scope_id'])==pair}
                arm_ids={d['delivery_id'] for d in ds}
                if pair not in mm or not all_ids<=arm_ids:valid=False;break
                m=mm[pair];arm_ads.append(ads[pair[0]])
                findings.append(f'{aid} ({", ".join(d["delivery_id"] for d in ds)}): spend {m.spend_usd} USD, qualifying outcomes {m.qualifying_outcomes}; {m.primary.name}={m.primary.value} ({m.primary.status}); {m.secondary.name}={m.secondary.value} percent ({m.secondary.status}), meets_limit={m.secondary.meets_limit}.')
        if not valid or len(arm_ads)<2:continue
        varied=[field for field in ('ad_copy','cta','media_path') if len({str(a[field]) for a in arm_ads})>1]
        fixed=[field for field in ('ad_copy','cta','media_path') if len({str(a[field]) for a in arm_ads})==1]
        result.append({'status':'analyzed','comparison_id':cid,'arms':list(arms),'varied':varied or ['complete ad versions'],'held_fixed':fixed,'finding':' '.join(findings)+' Descriptive complete-ad comparison; no individual creative element is credited.'})
        ledger.cite(cid,'Recorded comparison; arm IDs are scoped by this comparison ID')
    return result
