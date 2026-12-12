"""Offline creative fallback grounded only in exact catalog copy, not invented vision."""
def creative(cap,allocations,ledger):
    ads={a['ad_id']:a for a in cap.rows('ads')}
    selected=[];seen=set()
    for a in allocations:
        ad=ads[a['ad_variant_id']]
        if ad['ad_id'] in seen or not ad['ad_copy']:continue
        seen.add(ad['ad_id'])
        selected.append({'ad_variant_id':ad['ad_id'],'element':'catalog copy','reference':ad['ad_copy'],
            'proposed_change':'Retain the cited copy as the control. Creative interpretation and any placement-specific rewrite require human or model review; no media inspection is claimed.'})
        ledger.cite(ad['ad_id'],'Exact catalog copy used as control reference; media not visually inspected')
    return selected
