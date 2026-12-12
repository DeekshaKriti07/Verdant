import csv,json,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    run=ROOT/json.loads((ROOT/'code/runs/latest.json').read_text())['run_dir'];m=json.loads((run/'manifest.json').read_text())
    with (ROOT/m['requests']).open() as f:requests=list(csv.DictReader(f))
    with (ROOT/m['output']).open() as f:rows=list(csv.DictReader(f))
    random_indices=random.Random(42).sample(range(len(rows)),5)
    worst=sorted(range(len(rows)),key=lambda i:float(rows[i]['unallocated_budget_usd']),reverse=True)[:3]
    indices=list(dict.fromkeys([0,len(rows)//2-1,len(rows)-1]+random_indices+worst))
    cards=[{'input_row_1_based':i+1,'request':requests[i],'raw_output_row':rows[i]} for i in indices]
    (ROOT/'code/evaluation/raw_spotchecks.json').write_text(json.dumps({'selection':{'seed':42,'random_rows':[i+1 for i in random_indices],'worst_by_unallocated':[i+1 for i in worst]},'cases':cards},indent=2)+'\n')
    for card in cards:
        row=card['raw_output_row'];alloc=json.loads(row['allocations_json']);print(json.dumps({'row':card['input_row_1_based'],'case_id':row['case_id'],'allocation_count':len(alloc),'unallocated':row['unallocated_budget_usd'],'rationale_excerpt':row['rationale'][:220]}))
if __name__=='__main__':main()
