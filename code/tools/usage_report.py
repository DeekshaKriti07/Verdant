import argparse,json
from collections import defaultdict, Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser();p.add_argument('--run-dir',required=True);a=p.parse_args();run=Path(a.run_dir)
    manifest=json.loads((run/'manifest.json').read_text());entries=[json.loads(x) for x in (run/'calls.jsonl').read_text().splitlines() if x.strip()]
    calls=[entry for entry in entries if not entry.get('cache_hit',False)]
    cache_hits=sum(bool(entry.get('cache_hit')) for entry in entries)
    totals=defaultdict(lambda:[0,0,0,0.0,0,0]);unknown=False;missing_tokens=0
    for c in calls:
        t=totals[c['provider']+' / '+c['model']];t[0]+=1
        if c.get('input_tokens') is None or c.get('output_tokens') is None:
            missing_tokens += 1
        t[1]+=c.get('input_tokens') or 0;t[2]+=c.get('output_tokens') or 0
        if isinstance(c.get('reasoning_tokens'), int):
            t[4] += c['reasoning_tokens']; t[5] += 1
        if c.get('cost_usd') is None:unknown=True
        else:t[3]+=c['cost_usd']
    ins=sum(v[1] for v in totals.values());outs=sum(v[2] for v in totals.values());cost=sum(v[3] for v in totals.values());n=manifest['request_count']
    lines=['# Model usage — generated from call ledger','',f"Run: `{manifest['run_id']}`",f"Output SHA-256: `{manifest['output_sha256']}`",f"Requests: {n}",f"Ledger: `{run.relative_to(ROOT)}/calls.jsonl`",'', '| Provider / model | Calls | Input tokens | Output tokens | Reported reasoning tokens | Estimated cost USD |','|---|---:|---:|---:|---:|---:|']
    for k,v in totals.items():lines.append(f'| {k} | {v[0]} | {v[1]} | {v[2]} | {v[4] if v[5] else "unreported"} | {v[3]} |')
    lines += ['',f'Total calls: {len(calls)}',f'Total input/output tokens: {ins}/{outs}',f'Total tokens: {ins+outs}',f'Average tokens per request: {(ins+outs)/n if n else 0}',f'Estimated total cost USD: {"unknown" if unknown else cost}',f'Estimated cost per request USD: {"unknown" if unknown else cost/n if n else 0}',f'Determinism rate: {manifest.get("determinism_rate") if manifest.get("determinism_rate") is not None else "not measured"} (first 20 cases, three repeats, if measured)' , '', 'The ledger records actual requests to the model endpoint.' if calls else 'Offline run with zero model calls. Model-assisted requirements remain incomplete.']
    successful=[entry for entry in calls if entry.get('error_type') is None]
    assisted={entry['case_id'] for entry in successful}
    stages=Counter(entry.get('stage','unknown') for entry in successful)
    equivalents=[entry.get('list_price_equivalent_usd') for entry in calls]
    equivalent=sum(equivalents) if all(isinstance(v,(int,float)) for v in equivalents) else 'unknown (rates or usage missing)'
    lines += ['',f'Cache hits (not endpoint calls): {cache_hits}',
              f'Sessions in this run: {manifest.get("session_count",1)}',
              f'Run spanned sessions: {str(manifest.get("spanned_sessions",False)).lower()}',
              f'Rows with a successful live model response: {len(assisted)}/{n}',
              'This is stage participation, not evidence that the model improved the plan.',
              f'List-price equivalent USD: {equivalent}', '',
              '| Stage | Successful endpoint calls | Distinct assisted rows |',
              '|---|---:|---:|']
    for stage,count in sorted(stages.items()):
        lines.append(f'| {stage} | {count} | {len({entry["case_id"] for entry in successful if entry.get("stage","unknown")==stage})} |')
    lines.append('Failed attempts with unreported usage remain unknown; no tokens are invented. Reasoning tokens are already included in output tokens.')
    reasoning=sum(v[4] for v in totals.values())
    reasoning_known=sum(v[5] for v in totals.values())
    lines.append(f'Reasoning tokens reported: {reasoning} across {reasoning_known}/{len(calls)} attempts. '
                 'These are a subset of completion tokens and are not added to total tokens or cost.')
    if missing_tokens:
        lines.append(f'{missing_tokens} calls had unknown token usage. The token totals include reported usage only.')
    (ROOT/'code/evaluation/usage_report.md').write_text('\n'.join(lines)+'\n');print('usage_report.md generated from',len(calls),'actual ledger entries')
if __name__=='__main__':main()
