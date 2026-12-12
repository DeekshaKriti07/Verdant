import csv,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent.orchestrator import run_case
ROOT=Path(__file__).resolve().parents[2]
def main():
    with (ROOT/'dataset/marketing_requests.csv').open() as f:rows=list(csv.DictReader(f))[:20]
    matches=0
    for r in rows:
        hashes=[hashlib.sha256(json.dumps(run_case(ROOT,r)[0],sort_keys=True).encode()).hexdigest() for _ in range(3)]
        matches+=len(set(hashes))==1
    result={'cases':len(rows),'runs_per_case':3,'identical_cases':matches,'agreement_rate':matches/len(rows),'selection':'first 20 input rows, not random'}
    (ROOT/'code/docs/determinism.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
