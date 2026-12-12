"""Evaluate recorded test arms using only deliveries assigned to each arm."""
from collections import defaultdict

from ..ledger import Ledger
from ..metrics import compute


class Arm:
    def __init__(self, capsule, deliveries):
        self.capsule = capsule
        self.request = capsule.request
        self.deliveries = deliveries

    def rows(self, table):
        if table == 'delivery_report':
            return self.deliveries
        return self.capsule.rows(table)


def comparisons(cap, allocations, ledger, contract=None):
    deliveries = {d['delivery_id']: d for d in cap.rows('delivery_report')}
    ads = {a['ad_id']: a for a in cap.rows('ads')}
    scopes = {s['scope_id']: s for s in cap.rows('case_scopes')}
    funded = {(a['ad_variant_id'], a['scope']['scope_id']) for a in allocations}
    tests = defaultdict(lambda: defaultdict(list))
    for row in cap.rows('ab_tests'):
        tests[row['comparison_id']][row['arm_id']].append(row)
    result = []
    for comparison_id, arms in tests.items():
        if len(arms) < 2:
            continue
        evidence = Ledger()
        findings = []
        attributes = []
        for arm_id, records in arms.items():
            ids = sorted({record['delivery_id'] for record in records})
            arm_deliveries = [deliveries[i] for i in ids]
            if any(d['ad_id'] not in ads or scopes[d['scope_id']]['eligible'] != 1 for d in arm_deliveries):
                break
            metrics = compute(Arm(cap, arm_deliveries), evidence, contract)
            for metric in metrics:
                scope_id = metric.scope.scope_id
                ad = ads[metric.ad_variant_id]
                scope = scopes[scope_id]
                attributes.append({
                    'copy': ad['ad_copy'], 'CTA': ad['cta'], 'media': ad['media_path'],
                    **{key: scope[key] for key in (
                        'country', 'region', 'audience', 'platform', 'channel',
                        'device', 'os', 'language', 'age_band'
                    )},
                })
                primary = metric.primary
                secondary = metric.secondary
                decision = 'funded by rollout evidence' if (ad['ad_id'], scope_id) in funded else 'outside the rollout allocation'
                findings.append(
                    f'{arm_id}, {ad["ad_id"]} at {scope_id}: '
                    f'spend={metric.spend_usd:.2f} USD, qualifying outcomes={metric.qualifying_outcomes}; '
                    f'{primary.name}={primary.value} {primary.unit} ({primary.status}); '
                    f'{secondary.name}={secondary.value} percent ({secondary.numerator}/{secondary.denominator}) ({secondary.status}), '
                    f'limit {secondary.operator} {secondary.limit}, meets_limit={secondary.meets_limit}. '
                    f'This pair is {decision}.'
                )
        else:
            fields = {key: {attr[key] for attr in attributes} for key in attributes[0]}
            result.append({
                'status': 'analyzed', 'comparison_id': comparison_id, 'arms': list(arms),
                'varied': [key for key, values in fields.items() if len(values) > 1] or ['assigned cohorts'],
                'held_fixed': [key for key, values in fields.items() if len(values) == 1],
                'finding': ' '.join(findings) + ' Treat observed differences as descriptive evidence about the tested versions.',
            })
            ledger.cite(comparison_id, 'Published test design with native arm identities')
            for ref in evidence.evidence():
                ledger.cite(ref['source_id'], ref['detail'])
            ledger.comparison_recipes[comparison_id] = evidence.recipes
    return result
