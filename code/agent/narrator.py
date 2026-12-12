"""Templated fallback. Model-generated digits are rejected by the separate renderer."""
import re

from .schemas import Schema
from request_rules import routing_bounds

def render(template,values):
    scrubbed=re.sub(r'\{\{[^{}]+\}\}','',template)
    if re.search(r'\d|[$€£₹]',scrubbed):raise ValueError('model typed a numeric/currency literal')
    def replace(match):
        key=match.group(1)
        if key not in values:raise ValueError('unknown claim placeholder')
        return str(values[key])
    return re.sub(r'\{\{([^{}]+)\}\}',replace,template)

def narrate(request, scopes, metrics, allocations, left, holds, injections):
    by_scope = {scope['scope_id']: scope for scope in scopes}
    by_pair = {(metric.ad_variant_id, metric.scope.scope_id): metric for metric in metrics}
    placed = []
    for allocation in allocations:
        ad_id = allocation['ad_variant_id']
        scope_id = allocation['scope']['scope_id']
        scope = by_scope[scope_id]
        metric = by_pair[ad_id, scope_id]
        secondary = metric.secondary
        region = scope['region'] or scope['country']
        placed.append(
            f"{ad_id} at {scope_id} ({region}, {scope['channel']}, {scope['audience']}): "
            f"${allocation['allocation_usd']:.2f}. "
            f"Confirmed {metric.primary.name} {metric.primary.value:g} {metric.primary.unit}; "
            f"{secondary.name} was {secondary.value:g}% against {secondary.operator} {secondary.limit:g}%."
        )
    held = ', '.join(f"{h['ad_id']} @ {h['scope_id']}: {h['reason']}" for h in holds)
    text = '[needs_review=true] ' + (' '.join(placed) if placed else 'No placements funded from the verified evidence.')
    if held:
        text += f' Held candidates: {held}.'
    text += (
        f' Rollout budget left: ${left:.2f}. '
        'Reconsider held placements when the qualifying outcome and secondary reports mature, '
        'the protected metric clears its limit, or the applicable caps change.'
    )
    bounds = routing_bounds(request)
    if bounds:
        best, worst, additional = bounds
        text += (f' Routing audit: best case {best:g}%, worst case {worst:g}%; '
                 f'at most {max(0, additional)} additional misroutes fit the limit. '
                 'Resolve the remaining checkout classifications before revising the rollout.')
    if injections:
        text += ' Rejected text that attempted to override the spending constraints.'
    return text

class Narration(Schema):
    template: str


def narration_or_fallback(fallback, template, claims):
    try:
        if not template.strip() or not all('{{' + key + '}}' in template for key in claims):
            raise ValueError('required claim placeholder missing')
        if re.search(r'\b(?:one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|percent|dollars)\b',
                     re.sub(r'\{\{[^{}]+\}\}', '', template), re.I):
            raise ValueError('unsupported spelled-out quantity')
        return render(template, claims), {'source': 'model', 'stage': 'narration'}
    except ValueError as error:
        return fallback, {'source': 'template_fallback', 'reason': str(error)}
