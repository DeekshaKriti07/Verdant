"""One-command offline baseline. Model-assisted sample runs are explicitly opt-in."""
import asyncio,argparse,csv,hashlib,json,subprocess,sys,uuid
from datetime import datetime,timezone
from pathlib import Path
from agent.orchestrator import run_case
from agent.schemas import OutputRow
from agent.writer import write_rows
from agent.governor import BudgetPause
from agent.llm import CallConfig, ModelClient
from agent.routing import needs_model
from agent.semantic_judge import judge_case

ROOT=Path(__file__).resolve().parent.parent

def main():
    p=argparse.ArgumentParser();p.add_argument('--requests',default='dataset/marketing_requests.csv');p.add_argument('--output',default='output.csv');p.add_argument('--no-evaluate',action='store_true')
    p.add_argument('--model-config', type=Path, help='Explicitly approved JSON CallConfig; quotas remain enforced')
    p.add_argument('--resume-run', help='Resume an existing run ID with the same requests and model policy')
    p.add_argument('--semantic-judge', action='store_true', help='Explicit opt-in to metered independent semantic judgment')
    p.add_argument('--route', choices=('selective', 'all'), default='selective', help='Which requests may call the model')
    args=p.parse_args()
    source=ROOT/args.requests;out=ROOT/args.output
    if out.resolve()==source.resolve() or (ROOT/'dataset') in out.resolve().parents:raise SystemExit('Refusing to overwrite dataset inputs')
    with source.open(newline='',encoding='utf-8') as f:requests=list(csv.DictReader(f))
    config = None
    if args.model_config:
        config = CallConfig.model_validate_json(args.model_config.read_text())
        if not config.approved:
            p.error('model configuration must explicitly approve live calls')
        if config.billing_tier != 'free' or not config.enforce_quotas:
            p.error('live runs require Free tier and the token governor')
    if args.semantic_judge and (not config or not config.judge_model or config.judge_model.split('/')[0] == config.bulk_model.split('/')[0]):
        p.error('--semantic-judge requires an approved config and a different model family')
    input_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    dataset_hash = hashlib.sha256()
    for path in sorted((ROOT/'dataset').rglob('*')):
        if path.is_file():
            dataset_hash.update(str(path.relative_to(ROOT/'dataset')).encode())
            dataset_hash.update(hashlib.sha256(path.read_bytes()).digest())
    dataset_hash = dataset_hash.hexdigest()
    policy = config.model_dump(exclude={'account_limits', 'quota_path', 'approved'}) if config else None
    if args.semantic_judge:
        policy = {'model_config': policy, 'semantic_judge': True}
    if config:
        policy = {'calls': policy, 'route': args.route}
    fingerprint = hashlib.sha256(json.dumps(policy, sort_keys=True).encode()).hexdigest()
    if args.resume_run:
        if Path(args.resume_run).name != args.resume_run or args.resume_run in {'.', '..'}:
            p.error('resume-run must be a run ID, not a path')
        run_id = args.resume_run
        run_dir = ROOT / 'code/runs' / run_id
        try:
            state = json.loads((run_dir / 'checkpoint.json').read_text())
        except (FileNotFoundError, ValueError):
            p.error('resume checkpoint missing or invalid')
        if state['dataset_sha256'] != dataset_hash or state['input_sha256'] != input_hash or state['policy_sha256'] != fingerprint or state['output'] != str(out.relative_to(ROOT)):
            p.error('resume inputs, model policy or output differ from checkpoint')
    else:
        run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
        run_dir = ROOT / 'code/runs' / run_id
        run_dir.mkdir(parents=True, exist_ok=False)
        state = {'dataset_sha256': dataset_hash, 'input_sha256': input_hash, 'policy_sha256': fingerprint,
                 'output': str(out.relative_to(ROOT))}
        (run_dir / 'checkpoint.json').write_text(json.dumps(state)+'\n')
    checkpoints = run_dir / 'cases'
    checkpoints.mkdir(exist_ok=True)
    with (run_dir / 'sessions.jsonl').open('a') as sessions:
        sessions.write(json.dumps({'started_at': datetime.now(timezone.utc).isoformat(),
                                   'resumed': bool(args.resume_run)})+'\n')
    ledger = run_dir / 'calls.jsonl'
    ledger.touch()
    client = ModelClient(config, ledger) if config else None
    rows=[];failures=0
    with (run_dir/'traces.jsonl').open('w',encoding='utf-8') as traces,(run_dir/'failures.jsonl').open('a',encoding='utf-8') as errors:
        for index,r in enumerate(requests):
            saved = checkpoints / f'{index:05d}.json'
            if saved.is_file():
                record = json.loads(saved.read_text())
                if record['row']['case_id'] != r['case_id'] or record['trace']['input_index'] != index:
                    p.error('checkpoint case order mismatch')
                row, trace = record['row'], record['trace']
                failures += int(trace.get('mode') == 'failed-safe')
                rows.append(row)
                traces.write(json.dumps(trace,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
                continue
            routed = client if client is None or args.route == 'all' or needs_model(r) else None
            try:row,trace=run_case(ROOT,r,routed)
            except BudgetPause as pause:
                print(json.dumps({'run_id':run_id,'status':'quota_paused','completed_cases':index,
                                  'reason':str(pause)}),flush=True)
                return 3
            except Exception as exc:
                failures+=1
                # Never emit unverified numbers on exception; retain the entire budget.
                trace={'case_id':r['case_id'],'needs_review':True,'error_type':type(exc).__name__,'mode':'failed-safe'}
                row=OutputRow(case_id=r['case_id'],allocations_json=[],unallocated_budget_usd=float(r['budget_usd']),decision_metrics_json=[],creative_recommendations_json=[],comparisons_json=[],evidence_refs_json=[],rationale='[needs_review=true] EVIDENCE_GAP: case processing failed; all rollout budget retained. See failure trace.').model_dump()
                errors.write(json.dumps(trace)+'\n')
            if args.semantic_judge and routed:
                try:
                    trace['semantic_judge'] = asyncio.run(judge_case(ROOT,r,row,client))
                except BudgetPause as pause:
                    print(json.dumps({'run_id':run_id,'status':'quota_paused','completed_cases':index,
                                      'reason':str(pause)}),flush=True)
                    return 3
                except (RuntimeError,ValueError):
                    trace['semantic_judge'] = {'source':'unavailable','reason':'SEMANTIC_JUDGE_UNAVAILABLE_OR_INVALID'}
            trace['input_index']=index;trace['run_id']=run_id
            temporary = saved.with_suffix('.tmp')
            temporary.write_text(json.dumps({'row':row,'trace':trace},ensure_ascii=False,allow_nan=False)+'\n')
            temporary.replace(saved)
            traces.write(json.dumps(trace,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n');traces.flush()
            rows.append(row)
    write_rows(out,requests,rows)
    manifest={'run_id':run_id,'requests':str(source.relative_to(ROOT)),'output':str(out.relative_to(ROOT)),'request_count':len(requests),'failures':failures,'mode':'model-assisted' if config else 'deterministic-only','output_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'model_calls':sum(not json.loads(line).get('cache_hit',False) for line in ledger.read_text().splitlines()),'provenance_version':1,'determinism_rate':None}
    manifest['judge_model'] = config.judge_model if args.semantic_judge else None
    manifest['bulk_model'] = config.bulk_model if config else None
    manifest['session_count'] = len((run_dir/'sessions.jsonl').read_text().splitlines())
    manifest['spanned_sessions'] = manifest['session_count'] > 1
    determinism=ROOT/'code/docs/determinism.json'
    if not config and determinism.is_file():
        measured=json.loads(determinism.read_text());manifest['determinism_rate']=measured['agreement_rate'];manifest['determinism_measurement']=measured
    (run_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2),flush=True)
    if not args.no_evaluate:
        audit = subprocess.run([sys.executable,str(ROOT/'code/evaluation/accept.py'),'--run-dir',str(run_dir)])
        manifest['evaluation_exit'] = audit.returncode
        (run_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
        usage = subprocess.run([sys.executable,str(ROOT/'code/tools/usage_report.py'),'--run-dir',str(run_dir)])
        if audit.returncode or usage.returncode:
            print(json.dumps({'run_id':run_id,'status':'verification_failed',
                              'evaluation_exit':audit.returncode,'usage_exit':usage.returncode}),flush=True)
            return audit.returncode or usage.returncode
        if not failures:
            pointer = run_dir / 'latest.json'
            pointer.write_text(json.dumps({'run_dir':str(run_dir.relative_to(ROOT))})+'\n')
            pointer.replace(ROOT/'code/runs/latest.json')
    return 1 if failures else 0

if __name__=='__main__':raise SystemExit(main())
