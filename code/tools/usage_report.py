import argparse,json
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True);a=p.parse_args();run=Path(a.run_dir)
    manifest=json.loads((run/'manifest.json').read_text());calls=[json.loads(x) for x in (run/'calls.jsonl').read_text().splitlines() if x.strip()]
    totals=defaultdict(lambda:[0,0,0,0.0]);unknown=False
    for c in calls:
        t=totals[c['provider']+' / '+c['model']];t[0]+=1
        if c.get('input_tokens') is None or c.get('output_tokens') is None:raise ValueError('Unknown token usage: cannot report reliable totals')
        t[1]+=c['input_tokens'];t[2]+=c['output_tokens']
        if c.get('cost_usd') is None:unknown=True
        else:t[3]+=c['cost_usd']
    ins=sum(v[1] for v in totals.values());outs=sum(v[2] for v in totals.values());cost=sum(v[3] for v in totals.values());n=manifest['request_count']
    lines=['# Model usage — generated from call ledger','',f"Run: `{manifest['run_id']}`",f"Output SHA-256: `{manifest['output_sha256']}`",f"Requests: {n}",f"Ledger: `{run.relative_to(ROOT)}/calls.jsonl`",'', '| Provider / model | Calls | Input tokens | Output tokens | Estimated cost USD |','|---|---:|---:|---:|---:|']
    for k,v in totals.items():lines.append(f'| {k} | {v[0]} | {v[1]} | {v[2]} | {v[3]} |')
    lines += ['',f'Total calls: {len(calls)}',f'Total input/output tokens: {ins}/{outs}',f'Total tokens: {ins+outs}',f'Average tokens per request: {(ins+outs)/n if n else 0}',f'Estimated total cost USD: {"unknown" if unknown else cost}',f'Estimated cost per request USD: {"unknown" if unknown else cost/n if n else 0}',f'Determinism rate: {manifest.get("determinism_rate") if manifest.get("determinism_rate") is not None else "not measured"} (first 20 cases, three repeats, if measured)' , '', 'The empty ledger means zero actual calls for this offline run, not simulated model activity. Model-assisted requirements remain incomplete.']
    (ROOT/'code/evaluation/usage_report.md').write_text('\n'.join(lines)+'\n');print('usage_report.md generated from',len(calls),'actual ledger entries')
if __name__=='__main__':main()
