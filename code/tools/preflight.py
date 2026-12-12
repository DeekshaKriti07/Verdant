"""Local artifact checks; never uploads. Draft packaging never implies acceptance."""
import argparse,ast,csv,hashlib,json,re,zipfile,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    p=argparse.ArgumentParser();p.add_argument('--package-draft',action='store_true');a=p.parse_args()
    errors=[]
    for path in (ROOT/'code').rglob('*.py'):
        if '__pycache__' not in path.parts:
            try:ast.parse(path.read_text())
            except SyntaxError as exc:errors.append(str(path.relative_to(ROOT))+': '+str(exc))
    run=ROOT/json.loads((ROOT/'code/runs/latest.json').read_text())['run_dir'];m=json.loads((run/'manifest.json').read_text())
    output=ROOT/m['output']
    with output.open(newline='') as f:reader=csv.DictReader(f);rows=list(reader);header=reader.fieldnames
    with (ROOT/m['requests']).open(newline='') as f:requests=list(csv.DictReader(f))
    expected=['case_id','allocations_json','unallocated_budget_usd','decision_metrics_json','creative_recommendations_json','comparisons_json','evidence_refs_json','rationale']
    if header!=expected:errors.append('header mismatch')
    if m['requests'] != 'dataset/marketing_requests.csv' or len(requests) != 500:errors.append('not the scored request set')
    if m['failures']:errors.append('agent reported case failures')
    traces=[json.loads(line) for line in (run/'traces.jsonl').read_text().splitlines()]
    verdicts=json.loads((run/'verdicts.json').read_text())
    if any(record['verdict']=='FAIL' for record in verdicts):errors.append('evaluator reported case failures')
    for label, records in (('traces', traces), ('verdicts', verdicts)):
        if [v['case_id'] for v in records]!=[r['case_id'] for r in requests]:errors.append(label+' order/count mismatch')
    if len(rows)!=len(requests) or [r['case_id'] for r in rows]!=[r['case_id'] for r in requests]:errors.append('row order/count mismatch')
    if len({r['case_id'] for r in rows})!=len(rows):errors.append('duplicate IDs')
    if hashlib.sha256(output.read_bytes()).hexdigest()!=m['output_sha256']:errors.append('output hash mismatch')
    if b'\r\n' in output.read_bytes():errors.append('CRLF present')
    for r in rows:
        for key in expected:
            if key.endswith('_json'):
                try:
                    parsed=json.loads(r[key]);assert isinstance(parsed,list)
                    assert '\n' not in r[key] and '\r' not in r[key]
                except Exception:errors.append('invalid JSON '+r['case_id']+' '+key)
    log=(ROOT/'log.txt').read_text()
    entries = re.split(r'^## ', log, flags=re.M)[1:]
    if not entries or 'SESSION START' not in entries[0].splitlines()[0]:errors.append('session-start entry missing')
    if not any('SESSION START' not in block.splitlines()[0] for block in entries):errors.append('turn entry missing')
    for block in entries:
        if 'SESSION START' in block.split('\n')[0]:continue
        positions=[block.find(x) for x in ('User Prompt:','Agent Response Summary:','Actions:','Context:')]
        if min(positions)<0 or positions!=sorted(positions):errors.append('log section order error')
    sources=[]
    for path in (ROOT/'code').rglob('*'):
        if not path.is_file() or '__pycache__' in path.parts or '.pytest_cache' in path.parts:continue
        if path.suffix in ('.zip','.pyc') or (path.name.startswith('.env') and path.name!='.env.example'):continue
        if 'runs' in path.relative_to(ROOT/'code').parts and path.name!='latest.json' and not path.is_relative_to(run):continue
        if path.suffix in ('.py','.md','.json','.jsonl','.yaml','.txt'):
            text=path.read_text(errors='replace')
            if re.search(r'(?:xai-|sk-)[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',text):errors.append('possible secret in '+str(path.relative_to(ROOT)))
        sources.append(path)
    archive=ROOT/'code.zip'
    if a.package_draft and not errors:
        # A distinct filename preserves any existing draft archive.
        archive=ROOT/f"code-draft-{m['run_id']}-{uuid.uuid4().hex[:6]}.zip"
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
            for path in sources:z.write(path,path.relative_to(ROOT/'code'))
        with zipfile.ZipFile(archive) as z:
            if z.testzip():errors.append('archive CRC failure')
            for required in ('main.py','requirements.txt','README.md','evaluation/evaluation.md','evaluation/usage_report.md'):
                if required not in z.namelist():errors.append('archive missing '+required)
            if any(n.startswith(('dataset/','.git/','.venv/')) or n.endswith('.zip') for n in z.namelist()):errors.append('forbidden archive members')
    result={'run_id':m['run_id'],'rows':len(rows),'local_artifact_errors':errors,'draft_archive':str(archive) if a.package_draft and not errors else None,'submission_ready':False,
        'blockers':['live model and semantic requirements unverified','all cases WARN','selftest narrative blind spot','full session export missing','blind gold not supplied','operator final acceptance pending']}
    (ROOT/'code/evaluation/preflight.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
    return 1 if errors else 2
if __name__=='__main__':raise SystemExit(main())
