"""Draft a single-variable test without reserving any rollout budget."""
import asyncio
import json
import re
from typing import Literal

from ..schemas import Schema
from datetime import date, timedelta
from decimal import Decimal

PRICE = re.compile(r'\$([\d,]+(?:\.\d{1,2})?)\s+(?:of media\s+)?per arm\b', re.I)
FEE = re.compile(r'one-time\s+\$([\d,]+(?:\.\d{1,2})?)\s+setup fee\b', re.I)
DELIVERY = re.compile(r'(\d+)\s+(?:calendar\s+)?days?\s+of\s+(?:test\s+)?delivery\b', re.I)
REPORTING = re.compile(r'(\d+)\s+(?:calendar\s+)?days?\s+(?:of\s+)?reporting lag\b', re.I)
TEST = re.compile(r'\b(?:a/b test|test next|propose a test|recommend a test|design a test|design a comparison|test slot)\b', re.I)


def amount(match):
    return Decimal(match[1].replace(',', ''))


class TestVariable(Schema):
    variable: Literal['opening copy', 'image crop', 'video opening', 'CTA label']


def proposal(cap, allocations, left, ledger, client=None, brief=None, model_trace=None):
    request = cap.request
    question = request['question']
    price = PRICE.search(question)
    if not (price or TEST.search(question)):
        return None
    ads = {ad['ad_id']: ad for ad in cap.rows('ads')}
    eligible = [scope for scope in cap.rows('case_scopes') if scope['eligible'] == 1]
    if not eligible:
        return None
    slot = re.search(r'test slot in (.+?) using the balance', question, re.I)
    if slot:
        eligible = [scope for scope in eligible if scope['region'] and scope['region'].casefold() == slot[1].casefold()]
        if not eligible:
            return None
    for allocation in allocations:
        scope = next((s for s in eligible if s['scope_id'] == allocation['scope']['scope_id']), None)
        if scope:
            control = ads[allocation['ad_variant_id']]
            break
    else:
        scope = eligible[0]
        control = next((ads[d['ad_id']] for d in cap.rows('delivery_report')
                        if d['scope_id'] == scope['scope_id'] and d['ad_id'] in ads), None)
    if not control:
        return None

    # These are design hypotheses, never assertions about the current asset.
    request_text = question.split('Use the mature evidence', 1)[0].casefold()
    if 'crop' in request_text and control['media_path']:
        variable = 'image crop'
    else:
        variable = 'opening copy'
    media_paths = control['media_path'].lower().splitlines()
    options = {'opening copy': 'Lead with the requested product, eligibility, or action cue in the opening line'}
    if control['cta']:
        options['CTA label'] = 'Test a clearer action label for the same offer and destination'
    if any(path.endswith(('.jpg', '.jpeg', '.png', '.webp')) for path in media_paths):
        options['image crop'] = 'Tighter crop around the same advertised product'
    if any(path.endswith(('.mp4', '.webm', '.mov')) for path in media_paths):
        options['video opening'] = 'Trial a different opening scene from the same creative'
    if variable not in options:
        variable = 'opening copy'
    if client is not None:
        payload = {
            'task': 'Select the single test variable that best addresses the marketing request. Choose from allowed_variables.',
            'request': question, 'campaign_brief': brief, 'control_copy': control['ad_copy'],
            'control_cta': control['cta'], 'placement': scope['channel'],
            'allowed_variables': list(options),
        }
        try:
            choice = asyncio.run(client.structured(
                request['case_id'], json.dumps(payload, ensure_ascii=False), TestVariable, stage='test_design'
            ))
            if choice.variable not in options:
                raise ValueError('test variable unsupported by creative format')
        except (RuntimeError, ValueError) as exc:
            model_trace.update(status='fallback', error_type=type(exc).__name__)
        else:
            variable = choice.variable
            model_trace.update(status='selected', variable=variable)
    # Reuse a concrete cue stated in the request when the treatment changes copy.
    cue = re.search(r'\b(?:gives?|shows?|adds?|includes?)\s+(?:\w+\s+){0,4}?(?:a|an|the)\s+([\w -]+? cue)\b', question, re.I)
    treatment = options[variable]
    if cue and variable == 'opening copy':
        treatment = f'Show the {cue[1]} in the opening line'
    minimum = re.search(
        r'\b(?:at least|a minimum of)\s+([\d,]+)\s+'
        r'(observations|qualifying outcomes|confirmed outcomes|viewers)\s+per arm\b',
        question, re.I,
    )
    minimum_per_arm = int(minimum[1].replace(',', '')) if minimum else None
    sample_gate = f' and both arms reach {minimum_per_arm} {minimum[2]}' if minimum else ''
    axis = {'opening copy': 'copy', 'CTA label': 'CTA', 'image crop': 'media', 'video opening': 'media'}[variable]
    fixed = ['offer', 'audience', 'placement', 'dates', 'equal arm spend']
    if variable != 'CTA label':
        fixed.append('CTA label')
    if variable != 'opening copy':
        fixed.append('copy')
    if variable in {'CTA label', 'opening copy'}:
        fixed.append('media')
    fee = FEE.search(question)
    cost = 2 * amount(price) + (amount(fee) if fee else 0) if price else None
    delivery, reporting = DELIVERY.search(question), REPORTING.search(question)
    deadline = request.get('decision_deadline')
    fits_deadline = None
    if deadline and delivery and reporting:
        ready = date.fromisoformat(request['as_of']) + timedelta(days=int(delivery[1]) + int(reporting[1]))
        fits_deadline = ready <= date.fromisoformat(deadline)
    ledger.cite(control['ad_id'], 'Delivered control selected for a proposed comparison')
    ledger.cite(scope['scope_id'], 'Eligible placement for a proposed comparison')
    timing = ' Confirm delivery and reporting durations before booking.' if deadline and fits_deadline is None else ''
    return {
        'status': 'proposed', 'comparison_id': None,
        'arms': [f'Control {control["ad_id"]}', treatment],
        'varied': [variable], 'held_fixed': fixed,
        'decision_rule': (
            f'Randomize eligible viewers in {scope["scope_id"]}. Switch only after the reporting windows close'
            f'{sample_gate} and the treatment improves {request["objective"]} while meeting {request["secondary_metric"]} '
            f'{request["secondary_operator"]} {request["secondary_limit_pct"]} percent. Otherwise retain the control.'
            + timing
        ),
        'control_ad_id': control['ad_id'],
        'scope_id': scope['scope_id'],
        'treatment_overrides': {axis: treatment},
        'minimum_observations_per_arm': minimum_per_arm,
        'estimated_cost_usd': float(cost) if cost is not None else None,
        'available_for_test_usd': left,
        'fits_budget': cost <= Decimal(str(left)) if cost is not None else None,
        'fits_deadline': fits_deadline,
    }
