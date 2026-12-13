"""Estimate or run an explicitly approved Groq Contract comparison."""
import argparse
import asyncio
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import uuid

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'code'))
from agent.prompt_files import prompt_text
from agent.briefs import read_briefs
from agent.capsule import Capsule
from agent.contract_assist import AuditVerdict, compare_contract, contract_evidence
from agent.llm import CallConfig, ModelClient, REPO_ENV, read_api_key


def cohort(name):
    filename = 'marketing_requests.csv' if name == 'net_value' else 'sample_marketing_requests.csv'
    with (ROOT / 'dataset' / filename).open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    if name == 'net_value':
        return [row for row in rows if row['objective'] == 'net_value']
    return rows[:10] if name == 'pilot' else rows


def estimate(rows, briefs, cfg):
    sizes = []
    for row in rows:
        with Capsule(ROOT, row) as capsule:
            _, sources = contract_evidence(capsule, briefs.get(row['campaign_id']))
            # UTF-8 byte count is for planning. Provider tokenization may differ.
            sizes.append(len(json.dumps(sources, ensure_ascii=False).encode('utf-8')))
    cases = len(rows)
    return {
        'cases': cases, 'base_requests': 2 * cases, 'possible_review_requests': 3 * cases,
        'planning_input_tokens_all_reviews': sum(5 * (size + 900) for size in sizes),
        'completion_cap_all_reviews': 5 * cases * cfg.max_completion_tokens,
        'max_http_attempts_including_retries': 20 * cases,
        'billing_tier': cfg.billing_tier, 'estimated_charge_usd_on_free_tier': 0 if cfg.billing_tier == 'free' else None,
        'live_requests_made': 0,
    }


async def execute(rows, briefs, cfg, run):
    client = ModelClient(cfg, run / 'calls.jsonl')
    statuses = Counter()
    field_counts = defaultdict(Counter)
    for row in rows:
        with Capsule(ROOT, row) as capsule:
            brief = briefs.get(row['campaign_id'])
            review = await compare_contract(client, capsule, brief)
            differences = review.differences()
            statuses[review.status] += 1
            for field in review.deterministic.keys() | review.model.keys():
                outcome = 'unavailable' if review.status == 'unavailable' else (
                    'agree' if review.deterministic.get(field) == review.model.get(field) else 'disagree'
                )
                field_counts[field][outcome] += 1
            record = {'case_id': row['case_id'], 'status': review.status,
                      'differences': differences, 'sources': review.selected_sources,
                      'deterministic': review.deterministic, 'model': review.model,
                      'verified_clauses': review.verified_clauses}
            if review.status != 'agree':
                record['conservative_plan'] = {'allocations': [], 'unallocated_budget_usd': row['budget_usd']}
                if review.status == 'disagree':
                    adjudication = await compare_contract(client, capsule, brief, strong=True)
                    record['adjudication_status'] = adjudication.status
                    record['adjudication_differences'] = adjudication.differences()
                    record['adjudication_sources'] = adjudication.selected_sources
                    if cfg.judge_model:
                        try:
                            _, sources = contract_evidence(capsule, brief)
                            audit = await client.structured(
                                row['case_id'], json.dumps({'sources': sources, 'review': record}), AuditVerdict,
                                model=cfg.judge_model, stage='independent_audit',
                                system=prompt_text('contract_study.system.v1.1.txt'),
                            )
                            record['judge'] = audit.model_dump()
                        except RuntimeError:
                            record['judge'] = {'status': 'unavailable'}
                client.append_record(run / 'review_queue.jsonl', record)
            client.append_record(run / 'comparison.jsonl', record)
    summary = {'cases': len(rows), 'case_statuses': dict(statuses),
               'per_field': {k: dict(v) for k, v in sorted(field_counts.items())}}
    ledger = run / 'calls.jsonl'
    if ledger.exists():
        calls = [json.loads(line) for line in ledger.read_text().splitlines()]
        summary['ledger_totals'] = {
            'attempts': len(calls),
            **{key: sum(c.get(key) or 0 for c in calls)
               for key in ('input_tokens', 'output_tokens', 'reasoning_tokens')},
            'missing_usage': sum(c.get('input_tokens') is None for c in calls),
            'missing_reasoning_counts': sum(c.get('reasoning_tokens') is None for c in calls),
        }
    (run / 'agreement.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cohort', choices=('pilot', 'samples', 'net_value'), default='pilot')
    p.add_argument('--approve-live', action='store_true')
    p.add_argument('--approve-full-cohort', action='store_true')
    args = p.parse_args()
    settings = yaml.safe_load((ROOT / 'code/config/models.yaml').read_text())
    cfg = CallConfig(
        provider=settings['provider'], base_url=settings['base_url'],
        bulk_model=settings['bulk_model'], strong_model=settings['adjudication_model'],
        judge_model=settings['judge_model'], vision_model=settings['vision_model'],
        billing_tier=settings['billing_tier'], concurrency=settings['concurrency'],
        account_limits=settings.get('account_limits', {}), list_prices=settings.get('list_prices', {}),
        max_completion_tokens=512, approved=args.approve_live,
        input_usd_per_million=settings.get('input_usd_per_million'),
        output_usd_per_million=settings.get('output_usd_per_million'),
    )
    rows = cohort(args.cohort)
    briefs = read_briefs(ROOT / 'dataset/campaign_briefs')
    print(json.dumps(estimate(rows, briefs, cfg), indent=2), flush=True)
    if not args.approve_live:
        return 0
    if args.cohort != 'pilot' and not args.approve_full_cohort:
        p.error('Full cohorts require separate approval after the pilot.')
    if not read_api_key('GROQ_API_KEY', REPO_ENV):
        p.error('Set GROQ_API_KEY in the environment or repository .env; no request sent.')
    run = ROOT / 'code/runs' / ('study-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8])
    run.mkdir(parents=True)
    print('Study directory:', run)
    print(json.dumps(asyncio.run(execute(rows, briefs, cfg, run)), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
