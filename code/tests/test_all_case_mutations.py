"""All-case future/report mutation coverage; uses copies, never edits raw dataset."""
import csv,shutil,sqlite3
from pathlib import Path
from agent.orchestrator import run_case
ROOT=Path(__file__).resolve().parents[2]

def test_all_cases_future_and_pending(tmp_path):
    future=tmp_path/'future';pending=tmp_path/'pending'
    for target in (future,pending):
        (target/'dataset').mkdir(parents=True)
        for p in (ROOT/'dataset').glob('*.sqlite'):shutil.copy2(p,target/'dataset'/p.name)
    for table in ('outcome_reports','secondary_reports','ad_limits'):
        with sqlite3.connect(future/'dataset'/f'{table}.sqlite') as db:
            names=[r[1] for r in db.execute(f'PRAGMA table_info({table})')]
            key='limit_id' if table=='ad_limits' else 'report_id'
            expr=[("'future-canary-' || "+x) if x==key else ("date(settles_on, '+100 years')" if x=='settles_on' else (f"date({x}, '+100 years')" if x in ('reported_on','effective_on') else x)) for x in names]
            db.execute(f'INSERT INTO {table} SELECT '+','.join(expr)+f' FROM {table}')
    with sqlite3.connect(pending/'dataset/secondary_reports.sqlite') as db:db.execute('UPDATE secondary_reports SET numerator=NULL')
    with (ROOT/'dataset/marketing_requests.csv').open() as f:requests=list(csv.DictReader(f))
    for r in requests:
        baseline,_=run_case(ROOT,r);after,_=run_case(future,r)
        assert baseline==after
        altered,_=run_case(pending,r)
        assert not altered['allocations_json']
        assert all(m['secondary']['meets_limit'] is None for m in altered['decision_metrics_json'])
