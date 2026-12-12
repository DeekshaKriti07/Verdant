import csv,json,os
from pathlib import Path
from .schemas import OutputRow
COLUMNS=list(OutputRow.model_fields)

def write_rows(path:Path,requests,rows):
    if [r['case_id'] for r in requests]!=[r['case_id'] for r in rows]:raise ValueError('row pairing/order mismatch')
    if len({r['case_id'] for r in rows})!=len(rows):raise ValueError('duplicate case ID')
    tmp=path.with_suffix('.csv.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=COLUMNS,lineterminator='\n');writer.writeheader()
        for row in rows:
            validated=OutputRow.model_validate(row).model_dump(exclude_none=False)
            for field in COLUMNS:
                if field.endswith('_json'):validated[field]=json.dumps(validated[field],ensure_ascii=False,separators=(',',':'),allow_nan=False)
            writer.writerow(validated)
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
