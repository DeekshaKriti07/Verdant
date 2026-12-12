import sqlite3,csv,json
from pathlib import Path
p=Path(__file__).resolve().parents[2]/'dataset'
for name in ['outcome_reports','secondary_reports','ad_limits','ab_tests','case_scopes']:
 c=sqlite3.connect(f'file:{p/name}.sqlite?mode=ro',uri=True);c.row_factory=sqlite3.Row
 print('\n',name)
 for r in c.execute(f'SELECT * FROM {name} LIMIT 5'):print(dict(r))
 if name=='outcome_reports':
  print('STAGES',c.execute('select stage,count(*) from outcome_reports group by stage').fetchall())
  print('DEFINITIONS', [tuple(r) for r in c.execute('select distinct measurement_definition from outcome_reports limit 12')])
with (p/'marketing_requests.csv').open() as f:
 rows=list(csv.DictReader(f))
 for r in rows:
  if r['objective']=='net_value' and not r['outcome_value_usd']:print('BLANK VALUE EXAMPLE',json.dumps(r));break
