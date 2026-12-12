"""Read-only reconciliation probe. No monotonicity or finality inferred."""
import csv
import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

def main():
    db = sqlite3.connect(':memory:', uri=True)
    db.row_factory = sqlite3.Row
    for name in ('delivery_report','secondary_reports','outcome_reports','ad_limits','case_scopes'):
        db.execute(f'ATTACH DATABASE ? AS {name}', ((ROOT/'dataset'/f'{name}.sqlite').as_uri()+'?mode=ro',))
    rows = db.execute('''SELECT s.*, d.delivery_date FROM secondary_reports.secondary_reports s
        LEFT JOIN delivery_report.delivery_report d USING(delivery_id)''').fetchall()
    counters = dict(total=len(rows), nonnull_counts=0, closed_by_report_date=0,
                    before_window_end=0, missing_delivery=0, invalid_date=0)
    violations = []
    for r in rows:
        if r['numerator'] is None or r['denominator'] is None:
            continue
        counters['nonnull_counts'] += 1
        if r['delivery_date'] is None:
            counters['missing_delivery'] += 1
            continue
        try:
            end = date.fromisoformat(r['delivery_date']) + timedelta(days=r['window_days'])
            closed = end <= date.fromisoformat(r['reported_on'])
        except (ValueError, TypeError):
            counters['invalid_date'] += 1
            continue
        counters['closed_by_report_date' if closed else 'before_window_end'] += 1
        if not closed:
            violations.append(dict(r))
    print('WINDOW_TEST',json.dumps(counters, sort_keys=True))
    print('WINDOW_VIOLATIONS',json.dumps(violations, sort_keys=True))
    print('WINDOW_DAYS',json.dumps(sorted({r['window_days'] for r in rows})))
    with (ROOT/'dataset/marketing_requests.csv').open(newline='') as f:
        requests = list(csv.DictReader(f))
    db.execute('CREATE TABLE requests(case_id TEXT PRIMARY KEY, as_of TEXT)')
    db.executemany('INSERT INTO requests VALUES (?,?)', [(r['case_id'],r['as_of']) for r in requests])
    for table in ('outcome_reports','secondary_reports','ad_limits'):
        if table == 'ad_limits':
            join = f'''FROM {table}.{table} r JOIN case_scopes.case_scopes s USING(scope_id)
                       JOIN requests q USING(case_id)'''
        else:
            join = f'''FROM {table}.{table} r JOIN delivery_report.delivery_report d USING(delivery_id)
                       JOIN case_scopes.case_scopes s USING(scope_id) JOIN requests q USING(case_id)'''
        predicates = {'reported_after': 'r.reported_on > q.as_of'}
        if table == 'ad_limits':
            predicates.update(effective_after='r.effective_on > q.as_of',
                either_after='(r.reported_on > q.as_of OR r.effective_on > q.as_of)')
        for label, predicate in predicates.items():
            result = db.execute(f'SELECT count(*) AS joined_rows, count(DISTINCT r.{"limit_id" if table == "ad_limits" else "report_id"}) AS distinct_ids, count(DISTINCT q.case_id) AS cases {join} WHERE {predicate}').fetchone()
            print('FUTURE',table,label,json.dumps(dict(result)))
    print('BOUND_POLICY no bounds implemented; no cohort maximum or nondecreasing-numerator guarantee verified; bound-change case count UNVERIFIED')
    print('FINALITY date arithmetic tests closure only; it does not prove a report final')

if __name__ == '__main__':
    main()
