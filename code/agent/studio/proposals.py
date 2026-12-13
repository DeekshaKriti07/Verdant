from agent.governor import BudgetPause
"""Draft a single-variable test without reserving any rollout budget."""
import asyncio
import json
import re

from .proposal_draft import TestDraft, PROMPT, verify, fixed_labels, element_words
from datetime import date, timedelta
from decimal import Decimal

PRICE = re.compile(r'\$([\d,]+(?:\.\d{1,2})?)(?:\s+of media)?(?:\s+(?:for each|per) arm|-per-arm)\b', re.I)
FEE = re.compile(r'one-time\s+\$([\d,]+(?:\.\d{1,2})?)\s+setup fee\b', re.I)
DELIVERY = re.compile(r'(\d+)\s+(?:calendar\s+)?days?\s+of\s+(?:test\s+)?delivery\b', re.I)
REPORTING = re.compile(r'(\d+)\s+(?:calendar\s+)?days?\s+(?:of\s+)?reporting lag\b', re.I)
TEST = re.compile(
    r'\b(?:propose|recommend|design|draft|sketch|specify|run|write)\b[^.!?]{0,100}'
    r'\b(?:test|experiment|follow-up|testable sentence)\b|'
    r'\b(?:test next|test slot|future test|a/b test|controlled test|two-arm[^.!?]*test)\b',
    re.I,
)


def amount(match):
    return Decimal(match[1].replace(',', ''))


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

    model_trace = model_trace if model_trace is not None else {}
    # The context contains only retrieved text. Decoding/OCR outside this path remains unchanged.
    media_card = {'media_paths': control['media_path'].splitlines(), 'catalog_copy': control['ad_copy'],
                  'cta': control['cta']}
    try:
        delivery_ids = {d['delivery_id'] for d in cap.rows('delivery_report') if d['ad_id'] == control['ad_id']}
        media_card['published_segments'] = [
            {key: segment[key] for key in ('segment_report_id', 'segment_start_ms', 'segment_end_ms')}
            for segment in cap.rows('video_segment_metrics') if segment['delivery_id'] in delivery_ids
        ]
    except (KeyError, ValueError):
        media_card['published_segments'] = []
    media_card['on_screen_text'] = None
    context = {'control': control, 'question': question, 'media_card': media_card,
               'objective': request['objective'], 'secondary_metric': request['secondary_metric'],
               'secondary_operator': request['secondary_operator'],
               'secondary_limit_pct': request['secondary_limit_pct'],
               'element_words': element_words(question),
               'fixed_by_axis': {axis: fixed_labels(axis) for axis in ('copy', 'CTA', 'media')}}
    accepted = None
    rejections = []
    reason = 'MODEL_UNAVAILABLE'
    if client is not None:
        for attempt in range(2):
            try:
                draft = asyncio.run(client.structured(
                    request['case_id'], json.dumps({**context, 'repair_errors': rejections[-1] if rejections else []}, ensure_ascii=False),
                    TestDraft, model=client.config.bulk_model, stage='test_design',
                    system=PROMPT.read_text(encoding='utf-8'),
                ))
                errors = verify(draft, context)
            except BudgetPause:
                raise
            except (RuntimeError, ValueError) as exc:
                errors = [type(exc).__name__]
            if not errors:
                accepted = draft
                break
            rejections.append(errors)
        reason = 'MODEL_DRAFT_INVALID_AFTER_REPAIR'
    model_trace.update(status='selected' if accepted else 'fallback', attempts=(attempt + 1 if client else 0),
                       rejections=rejections, rejection_count=len(rejections),
                       needs_review=None if accepted else reason)
    if accepted:
        variable = {'copy': 'opening copy', 'CTA': 'CTA label', 'media': 'video opening'}[accepted.axis]
        axis = accepted.axis
        treatment = accepted.replacement_text
        fixed = accepted.held_fixed
    else:
        variable, axis = 'opening copy', 'copy'
        treatment = control['ad_copy'] or control['cta'] or 'No verified creative text'
        fixed = ['offer', 'audience', 'placement', 'dates', 'equal arm spend', 'CTA label', 'copy', 'media']
    minimum = re.search(
        r'\b(?:at least|a minimum of)\s+([\d,]+)\s+'
        r'(observations|qualifying outcomes|confirmed outcomes|viewers)\s+per arm\b',
        question, re.I,
    )
    minimum_per_arm = int(minimum[1].replace(',', '')) if minimum else None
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
    return {
        'status': 'proposed', 'comparison_id': None,
        'arms': accepted.arms if accepted else [f'Control {control["ad_id"]}', f'Review required for treatment of {control["ad_id"]}'],
        'varied': [variable] if accepted else [], 'held_fixed': fixed,
        'finding': None if accepted else f'needs_review={reason}; proposed treatment is unverified.',
        'decision_rule': (accepted.decision_rule if accepted else
                          f'needs_review={reason}. No switching decision authorized pending a verified treatment.'),
        'review_reason': None if accepted else reason,
        'named_element': accepted.named_element if accepted else None,
        'source_quote': accepted.source_quote if accepted else None,
        'control_ad_id': control['ad_id'],
        'scope_id': scope['scope_id'],
        'treatment_overrides': {axis: treatment} if accepted else {},
        'minimum_observations_per_arm': minimum_per_arm,
        'estimated_cost_usd': float(cost) if cost is not None else None,
        'available_for_test_usd': left,
        'fits_budget': cost <= Decimal(str(left)) if cost is not None else None,
        'fits_deadline': fits_deadline,
    }
