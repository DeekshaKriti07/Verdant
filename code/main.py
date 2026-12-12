"""One-command offline baseline. Model-assisted sample runs are explicitly opt-in."""
import argparse,csv,hashlib,json,subprocess,sys,uuid
from datetime import datetime,timezone
from pathlib import Path
from agent.orchestrator import run_case
from agent.schemas import OutputRow
from agent.writer import write_rows
from agent.llm import CallConfig, ModelClient

ROOT=Path(__file__).resolve().parent.parent

def main():
    p=argparse.ArgumentParser();p.add_argument('--requests',default='dataset/marketing_requests.csv');p.add_argument('--output',default='output.csv');p.add_argument('--no-evaluate',action='store_true')
    p.add_argument('--model-config', type=Path, help='Approved JSON CallConfig for a short sample run')
    args=p.parse_args()
    source=ROOT/args.requests;out=ROOT/args.output
    if out.resolve()==source.resolve() or (ROOT/'dataset') in out.resolve().parents:raise SystemExit('Refusing to overwrite dataset inputs')
    with source.open(newline='',encoding='utf-8') as f:requests=list(csv.DictReader(f))
    config = None
    if args.model_config:
        config = CallConfig.model_validate_json(args.model_config.read_text())
        if not config.approved:
            p.error('model configuration must explicitly approve live calls')
        if source.resolve() == ROOT / 'dataset/marketing_requests.csv' or len(requests) > 10:
            p.error('live model testing is limited to a separate CSV of at most 10 sample requests')
        if out.resolve() == ROOT / 'output.csv' or not args.no_evaluate:
            p.error('model samples require a separate --output path and --no-evaluate')
    run_id=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]
    run_dir=ROOT/'code/runs'/run_id;run_dir.mkdir(parents=True,exist_ok=False)
    ledger = run_dir / 'calls.jsonl'
    ledger.touch()
    client = ModelClient(config, ledger) if config else None
    rows=[];failures=0
    with (run_dir/'traces.jsonl').open('w',encoding='utf-8') as traces,(run_dir/'failures.jsonl').open('a',encoding='utf-8') as errors:
        for index,r in enumerate(requests):
            try:row,trace=run_case(ROOT,r,client)
            except Exception as exc:
                failures+=1
                # Never emit unverified numbers on exception; retain the entire budget.
                trace={'case_id':r['case_id'],'needs_review':True,'error_type':type(exc).__name__,'mode':'failed-safe'}
                row=OutputRow(case_id=r['case_id'],allocations_json=[],unallocated_budget_usd=float(r['budget_usd']),decision_metrics_json=[],creative_recommendations_json=[],comparisons_json=[],evidence_refs_json=[],rationale='[needs_review=true] EVIDENCE_GAP: case processing failed; all rollout budget retained. See failure trace.').model_dump()
                errors.write(json.dumps(trace)+'\n')
            trace['input_index']=index;trace['run_id']=run_id
            traces.write(json.dumps(trace,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n');traces.flush()
            rows.append(row)
    write_rows(out,requests,rows)
    manifest={'run_id':run_id,'requests':str(source.relative_to(ROOT)),'output':str(out.relative_to(ROOT)),'request_count':len(requests),'failures':failures,'mode':'model-assisted-sample' if config else 'deterministic-only','output_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'model_calls':len(ledger.read_text().splitlines()),'provenance_version':1,'determinism_rate':None}
    determinism=ROOT/'code/docs/determinism.json'
    if not config and determinism.is_file():
        measured=json.loads(determinism.read_text());manifest['determinism_rate']=measured['agreement_rate'];manifest['determinism_measurement']=measured
    (run_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2),flush=True)
    if not args.no_evaluate:
        subprocess.run([sys.executable,str(ROOT/'code/evaluation/accept.py'),'--run-dir',str(run_dir)],check=True)
        subprocess.run([sys.executable,str(ROOT/'code/tools/usage_report.py'),'--run-dir',str(run_dir)],check=True)
        if not failures:
            pointer = run_dir / 'latest.json'
            pointer.write_text(json.dumps({'run_dir':str(run_dir.relative_to(ROOT))})+'\n')
            pointer.replace(ROOT/'code/runs/latest.json')
    return 1 if failures else 0

if __name__=='__main__':raise SystemExit(main())
