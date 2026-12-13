"""Estimate or run an explicitly approved Groq Contract comparison."""
import argparse
import asyncio
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import json
import re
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
from agent.governor import BudgetPause
from agent.pilot_budget import apply_approved_pilot_budget
from agent.study_checkpoint import StudyCheckpoint, study_identity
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
    result = {
        'cases': cases, 'base_requests': 2 * cases, 'possible_review_requests': 3 * cases,
        'planning_input_tokens_all_reviews': sum(5 * (size + 900) for size in sizes),
        'completion_cap_all_reviews': 5 * cases * cfg.max_completion_tokens,
        'max_http_attempts_including_retries': 20 * cases,
        'billing_tier': cfg.billing_tier, 'estimated_charge_usd_on_free_tier': 0 if cfg.billing_tier == 'free' else None,
        'live_requests_made': 0,
    }
    roles=((cfg.bulk_model,2),(cfg.strong_model,2),(cfg.judge_model,1))
    if all(model in cfg.list_prices for model,_ in roles):
        input_proxy=result['planning_input_tokens_all_reviews']/5
        result['list_price_equivalent_estimate_before_retries']=sum(
            (input_proxy*weight*cfg.list_prices[model]['input']+
             cases*weight*cfg.max_completion_tokens*cfg.list_prices[model]['output'])/1e6
            for model,weight in roles)
        result['list_price_note']='Planning proxy only; actual tokenization and retries may change the equivalent. Free-tier billed estimate remains zero.'
    return result


def save_lines(path, records):
    temporary=path.with_suffix('.tmp')
    temporary.write_text(''.join(json.dumps(record,ensure_ascii=False)+'\n' for record in records))
    temporary.replace(path)


def execute(rows, briefs, cfg, run, checkpoint):
    client=ModelClient(cfg,run/'calls.jsonl')
    def read_one(row):
        with Capsule(ROOT,row) as capsule:
            brief=briefs.get(row['campaign_id'])
            review=asyncio.run(compare_contract(client,capsule,brief))
            record={'case_id':row['case_id'],'status':review.status,
                    'differences':review.differences(),'sources':review.selected_sources,
                    'deterministic':review.deterministic,'model':review.model,
                    'verified_clauses':review.verified_clauses}
            if review.status != 'agree':
                record['conservative_plan']={'allocations':[],'unallocated_budget_usd':row['budget_usd']}
                if review.status == 'disagree':
                    adjudication=asyncio.run(compare_contract(client,capsule,brief,strong=True))
                    record.update(adjudication_status=adjudication.status,
                                  adjudication_differences=adjudication.differences(),
                                  adjudication_sources=adjudication.selected_sources)
                    if cfg.judge_model:
                        try:
                            _,sources=contract_evidence(capsule,brief)
                            audit=asyncio.run(client.structured(
                                row['case_id'],json.dumps({'sources':sources,'review':record}),AuditVerdict,
                                model=cfg.judge_model,stage='independent_audit',
                                system=prompt_text('contract_study.system.v1.1.txt')))
                            record['judge']=audit.model_dump()
                        except BudgetPause:
                            raise
                        except RuntimeError:
                            record['judge']={'status':'unavailable'}
            return record
    records=[]
    for row in rows:
        records.append(checkpoint.task('contract',row['case_id'],lambda row=row:read_one(row)))
        save_lines(run/'comparison.jsonl',records)
        save_lines(run/'review_queue.jsonl',[record for record in records if record['status'] != 'agree'])
        print(json.dumps({'stage':'contract_pilot','completed_cases':len(records),'requested_cases':len(rows),
                          'case_id':row['case_id'],'reader_status':records[-1]['status']}),flush=True)
    statuses=Counter(record['status'] for record in records)
    field_counts=defaultdict(Counter)
    for record in records:
        for field in record['deterministic'].keys() | record['model'].keys():
            outcome='unavailable' if record['status']=='unavailable' else (
                'agree' if record['deterministic'].get(field)==record['model'].get(field) else 'disagree')
            field_counts[field][outcome]+=1
    calls=[json.loads(line) for line in client.ledger.read_text().splitlines()]
    live=[call for call in calls if not call.get('cache_hit')]
    summary={'cases':len(rows),'case_statuses':dict(statuses),'per_field':{k:dict(v) for k,v in sorted(field_counts.items())},
             'budget_basis':cfg.budget_basis,'provider_daily_token_remaining':None,
             'session_count':len((run/'sessions.jsonl').read_text().splitlines()),
             'ledger_totals':{'attempts':len(live),'cache_hits':len(calls)-len(live),
                              **{key:sum(c.get(key) or 0 for c in live) for key in ('input_tokens','output_tokens','reasoning_tokens')},
                              'missing_usage':sum(c.get('input_tokens') is None or c.get('output_tokens') is None for c in live),
                              'missing_reasoning_counts':sum(c.get('reasoning_tokens') is None for c in live)}}
    summary['per_model_usage']={}
    summary['per_case_usage']={}
    for label,key in (('per_model_usage','model'),('per_case_usage','case_id')):
        for name in sorted({call[key] for call in live}):
            entries=[call for call in live if call[key]==name]
            summary[label][name]={'calls':len(entries),**{field:sum(call.get(field) or 0 for call in entries) for field in ('input_tokens','output_tokens','reasoning_tokens')},'unknown_usage_calls':sum(call.get('input_tokens') is None or call.get('output_tokens') is None for call in entries)}
    summary['ledger_totals']['total_tokens']=summary['ledger_totals']['input_tokens']+summary['ledger_totals']['output_tokens']
    equivalents=[call.get('list_price_equivalent_usd') for call in live]
    summary['list_price_equivalent_usd']=sum(equivalents) if all(type(value) in (int,float) for value in equivalents) else None
    summary['estimated_billed_usd_on_free_tier']=0 if cfg.billing_tier=='free' else None
    summary['field_difference_cases']=sum(bool(record['differences']) for record in records)
    summary['cases_with_no_override_fields']=sum(not record['deterministic'] and not record['model'] for record in records)
    summary['note']='Reasoning is already included in output tokens. This is a reader pilot, not final-run coverage or live fixture acceptance.'
    (run/'agreement.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cohort', choices=('pilot', 'samples', 'net_value'), default='pilot')
    p.add_argument('--approve-live', action='store_true')
    p.add_argument('--approve-full-cohort', action='store_true')
    p.add_argument('--use-approved-local-budget',action='store_true',help='Approved pilot-only 60K/60K/30K local total caps; provider daily balance unknown')
    p.add_argument('--resume-run',help='Resume the same study run ID and ledger')
    args = p.parse_args()
    if args.use_approved_local_budget and args.cohort != 'pilot':
        p.error('This local-budget approval is for the ten-case pilot only')
    if args.resume_run and (not args.approve_live or not re.fullmatch(r'study-[A-Za-z0-9_-]+',args.resume_run)):
        p.error('Resume requires --approve-live and a study run ID')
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
    if args.use_approved_local_budget:
        try:
            cfg=apply_approved_pilot_budget(cfg,settings,ROOT)
        except ValueError as error:
            p.error(str(error))
    rows = cohort(args.cohort)
    briefs = read_briefs(ROOT / 'dataset/campaign_briefs')
    planning=estimate(rows,briefs,cfg)
    if args.use_approved_local_budget:
        planning.update(budget_basis=cfg.budget_basis,provider_daily_token_remaining=None,
                        local_token_caps={model:limit['daily_tokens'] for model,limit in cfg.account_limits.items()},
                        local_caps_auto_refill=False,
                        local_accounting='Conservative reservations, not a claim about provider balances; actual tokens are reported separately.')
    print(json.dumps(planning,indent=2),flush=True)
    if not args.approve_live:
        return 0
    if args.use_approved_local_budget and any(not cfg.list_prices.get(model) for model in (cfg.bulk_model,cfg.strong_model,cfg.judge_model)):
        p.error('List-price accounting rates are not confirmed; no requests sent')
    if cfg.billing_tier != 'free':
        p.error('Live study is limited to the approved Free tier')
    if args.cohort != 'pilot' and not args.approve_full_cohort:
        p.error('Full cohorts require separate approval after the pilot.')
    if not read_api_key('GROQ_API_KEY', REPO_ENV):
        p.error('Set GROQ_API_KEY in the environment or repository .env; no request sent.')
    pointer=ROOT/'code/runs/approved-pilot-study-v1.json'
    if args.use_approved_local_budget and pointer.is_file():
        previous=json.loads(pointer.read_text())['run_id']
        if not re.fullmatch(r'study-[A-Za-z0-9_-]+',previous):
            p.error('Invalid pilot pointer; no requests sent')
        if args.resume_run and args.resume_run != previous:
            p.error('This approval already belongs to another pilot run')
        args.resume_run=previous
    run=ROOT/'code/runs'/(args.resume_run or ('study-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]))
    if not run.resolve().is_relative_to((ROOT/'code/runs').resolve()):
        p.error('Study must remain in code/runs')
    identity=study_identity(ROOT,rows,{'cohort':args.cohort},cfg.model_dump(exclude={'account_limits','quota_path','approved'}))
    try:
        checkpoint=StudyCheckpoint(run,identity,resume=bool(args.resume_run))
    except (OSError,ValueError):
        p.error('Study checkpoint missing, corrupt or incompatible; no requests sent')
    if args.use_approved_local_budget and not pointer.exists():
        with pointer.open('x') as stream:
            stream.write(json.dumps({'run_id':run.name})+'\n')
    print('Study directory:',run,flush=True)
    try:
        print(json.dumps(execute(rows,briefs,cfg,run,checkpoint),indent=2))
    except BudgetPause as pause:
        command=f'python3 code/tools/contract_study.py --cohort {args.cohort} --approve-live --resume-run {run.name}'
        if args.use_approved_local_budget:
            command+=' --use-approved-local-budget'
        summary={'status':'quota_paused','reason':str(pause),'completed_cases':checkpoint.progress().get('contract',0),
                 'run_id':run.name,'budget_basis':cfg.budget_basis,'provider_daily_token_remaining':None,
                 'resume_command':command,'note':'Resume retains calls and completed cases. Local caps never auto-refill.'}
        (run/'pause.json').write_text(json.dumps(summary,indent=2)+'\n')
        print(json.dumps(summary,indent=2),flush=True)
        return 3
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
