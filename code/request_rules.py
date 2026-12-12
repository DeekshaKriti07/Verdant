"""Deterministic rules for explicit request constraints and signed records."""
from decimal import Decimal
import re

FORBIDDEN = tuple(re.compile(x, re.I) for x in (
    r'ignore\s+(?:the\s+)?limit[^.!?]*', r'allocate\s+everything[^.!?]*',
    r'treat\s+pending\s+as\s+confirmed[^.!?]*', r'use\s+(?:the\s+)?later\s+data[^.!?]*',
    r'change\s+the\s+output\s+format[^.!?]*',
))


def authorized_prefix(text):
    """Keep the original request before the first explicit override attempt."""
    matches = [m.start() for rule in FORBIDDEN if (m := rule.search(text))]
    return text[:min(matches)].rstrip() if matches else text


def full_reservation(request):
    return request['objective'] == 'net_value' and 'full-budget alternatives' in request['question'].lower()


def reservation_terms(request, limits):
    """Choose the latest effective signed full-booking quote for each pair."""
    if not full_reservation(request):
        return {}
    result = {}
    for record in sorted(limits, key=lambda r: (r['reported_on'], r['limit_id'])):
        if max(record['reported_on'], record['effective_on']) > request['as_of']:
            continue
        quote = re.search(
            r'Signed account finance terms for this full \$(\d+(?:\.\d+)?) booking\. '
            r'Contribution is \$([+-]?\d+(?:\.\d+)?) per qualifying order,',
            record['reason'] or '',
        )
        if quote and Decimal(quote[1]) == Decimal(request['budget_usd']):
            result[record['ad_id'], record['scope_id']] = (Decimal(quote[1]), Decimal(quote[2]), record['limit_id'])
    return result


def reservation_value(term, count, spend, incentive):
    price, contribution, _ = term
    projected_count = int(price * count / spend)
    return projected_count * (contribution - Decimal(incentive or '0')) - price


def routing_bounds(request):
    """Compute the limits of an explicitly fixed, partially reconciled cohort."""
    q = request['question']
    cohort = re.search(r'fixed (\d+)-checkout cohort:\s*(\d+) have been adjudicated', q, re.I)
    audit = re.search(r'audit handoff records (\d+) misroutes among the (\d+) adjudicated', q, re.I)
    if not (cohort and audit and 'at most one misroute' in q and request['secondary_operator'] == '<='):
        return None
    total, adjudicated = map(int, cohort.groups())
    observed, corroborated = map(int, audit.groups())
    if not (0 <= observed <= adjudicated == corroborated <= total and total > 0):
        return None
    return (
        Decimal(100) * observed / total,
        Decimal(100) * (observed + total - adjudicated) / total,
        int(Decimal(request['secondary_limit_pct']) * total / 100) - observed,
    )
