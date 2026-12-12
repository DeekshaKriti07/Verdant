"""Read-only Phase 0 inventory; no agent imports or output.csv writes."""
import csv
import json
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'dataset'

def main():
    dictionary = ['# Data dictionary — introspected SQLite schemas', '']
    for path in sorted(DATA.glob('*.sqlite')):
        with sqlite3.connect(f'{path.as_uri()}?mode=ro', uri=True) as db:
            for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
                quoted = '"' + table.replace('"', '""') + '"'
                cols = db.execute(f'PRAGMA table_info({quoted})').fetchall()
                count = db.execute(f'SELECT count(*) FROM {quoted}').fetchone()[0]
                print(path.name, table, count, json.dumps(cols))
                dictionary += [f'## {path.name} / {table} ({count} rows)', '',
                               '| Column | Type | NOT NULL | Primary key |', '|---|---|---|---|']
                dictionary += [f'| {c[1]} | {c[2]} | {bool(c[3])} | {bool(c[5])} |' for c in cols]
                dictionary += ['']
    (ROOT/'code/docs/data_dictionary.md').write_text('\n'.join(dictionary), encoding='utf-8')
    for name in ('marketing_requests.csv', 'sample_marketing_requests.csv', 'sample_output.csv'):
        with (DATA/name).open(newline='', encoding='utf-8') as stream:
            reader = csv.DictReader(stream)
            rows = list(reader)
            print(name, 'rows=', len(rows), 'columns=', reader.fieldnames)
        if name == 'marketing_requests.csv':
            for column in reader.fieldnames:
                if any(term in column for term in ('objective', 'operator', 'primary')):
                    print('COUNTS', column, dict(Counter(r[column] for r in rows)))
        if name == 'sample_output.csv':
            stats = Counter()
            prefixes = Counter()
            for row in rows:
                funded = {(a['ad_variant_id'], a['scope']['scope_id']) for a in json.loads(row['allocations_json'])}
                for m in json.loads(row['decision_metrics_json']):
                    group = 'funded' if (m['ad_variant_id'],m['scope']['scope_id']) in funded else 'unfunded'
                    for field in ('primary','secondary'):
                        stats[(group,field,'status',str(m[field].get('status')))] += 1
                    stats[(group,'secondary','meets_limit',str(m['secondary'].get('meets_limit')))] += 1
                for ref in json.loads(row['evidence_refs_json']):
                    prefixes[ref['source_id'].split('_')[0]] += 1
            print('SAMPLE_CONVENTIONS', json.dumps([{'key': k,'count':v} for k,v in sorted(stats.items())]))
            print('SOURCE_PREFIXES',json.dumps(dict(prefixes)))
    with sqlite3.connect(f'{(DATA/"ads.sqlite").as_uri()}?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(r) for r in db.execute('SELECT * FROM ads')]
        print('MEDIA text_only=',sum(not (r.get('media_path') or '').strip() for r in rows),
              'multiline=',sum('\n' in (r.get('media_path') or '').strip() for r in rows))
    print('MEDIA_FILES',dict(Counter(p.suffix.lower() for p in (DATA/'media').rglob('*') if p.is_file())))

if __name__ == '__main__':
    main()
