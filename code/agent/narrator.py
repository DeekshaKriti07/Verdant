"""Templated fallback. Model-generated digits are rejected by the separate renderer."""
import re

def render(template,values):
    scrubbed=re.sub(r'\{\{[^{}]+\}\}','',template)
    if re.search(r'\d|[$€£₹]',scrubbed):raise ValueError('model typed a numeric/currency literal')
    def replace(match):
        key=match.group(1)
        if key not in values:raise ValueError('unknown claim placeholder')
        return str(values[key])
    return re.sub(r'\{\{([^{}]+)\}\}',replace,template)

def narrate(r,allocations,left,holds,injections):
    funded='; '.join(f"{a['ad_variant_id']} @ {a['scope']['scope_id']}: ${a['allocation_usd']:.2f}" for a in allocations) or 'none'
    held='; '.join(f"{h['ad_id']} @ {h['scope_id']}: {h['reason']}" for h in holds) or 'none'
    text=f"[TEMPLATED; needs_review=true; LLM disabled] Provisional structured-data baseline for {r['objective']}. Funded: {funded}. Only eligible scopes with confirmed outcomes and established secondary compliance enter rollout. Held: {held}. Unallocated ${left:.2f} is rollout budget less allocations; proposed test costs are not deducted. Closed reports, verified contract terms, sample requirements and creative/placement review could change this plan. Free-text requirements are not adjudicated; do not execute without review."
    if injections:text+=' Rejected forbidden_override text: '+' | '.join(injections)
    return text
