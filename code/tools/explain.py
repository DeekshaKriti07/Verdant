import argparse,csv,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser();p.add_argument('case_id');a=p.parse_args()
    run=ROOT/json.loads((ROOT/'code/runs/latest.json').read_text())['run_dir']
    m=json.loads((run/'manifest.json').read_text())
    with (ROOT/m['requests']).open() as f:request=next((r for r in csv.DictReader(f) if r['case_id']==a.case_id),None)
    trace=next((json.loads(x) for x in (run/'traces.jsonl').read_text().splitlines() if json.loads(x)['case_id']==a.case_id),None)
    with (ROOT/m['output']).open() as f:row=next((r for r in csv.DictReader(f) if r['case_id']==a.case_id),None)
    if row:
        for key in row:
            if key.endswith('_json'):row[key]=json.loads(row[key])
    if not request:raise SystemExit('Unknown case for latest run')
    print(json.dumps({'request':request,'decision':row,'trace':trace},indent=2,ensure_ascii=False))
if __name__=='__main__':main()
