import csv,json,sqlite3
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];DATA=ROOT/'dataset'
def main():
    with (DATA/'marketing_requests.csv').open() as f:requests=list(csv.DictReader(f))
    nv=[r for r in requests if r['objective']=='net_value']
    print('H3_NET_VALUE',len(nv),'BLANK',sum(not r['outcome_value_usd'].strip() for r in nv))
    db=sqlite3.connect(':memory:', uri=True);db.row_factory=sqlite3.Row
    for t in ('outcome_reports','secondary_reports','ad_limits','ads','ab_tests','delivery_report','case_scopes'):
        db.execute(f'ATTACH DATABASE ? AS {t}',((DATA/f'{t}.sqlite').as_uri()+'?mode=ro',))
    print('H5_OUTCOME_MULTI_VERSION_GROUPS',db.execute('SELECT count(*) FROM (SELECT delivery_id,event,stage FROM outcome_reports.outcome_reports GROUP BY delivery_id,event,stage HAVING count(*)>1)').fetchone()[0])
    print('H5_OUTCOME_SETTLES_AFTER_PUBLICATION',db.execute('SELECT count(*) FROM outcome_reports.outcome_reports WHERE settles_on>reported_on').fetchone()[0])
    revisions=defaultdict(list)
    for row in db.execute('SELECT * FROM secondary_reports.secondary_reports ORDER BY reported_on,report_id'):revisions[row['delivery_id'],row['metric']].append(dict(row))
    decreases=[];growth=[]
    for key,rows in revisions.items():
        for before,after in zip(rows,rows[1:]):
            if any(before[k] is not None and after[k] is not None and after[k]<before[k] for k in ('numerator','denominator')):decreases.append([before['report_id'],after['report_id']])
            if before['denominator'] is not None and after['denominator'] is not None and after['denominator']>before['denominator']:growth.append([before['report_id'],after['report_id']])
    print('SECONDARY_DECREASES',json.dumps(decreases));print('DENOMINATOR_GROWTH',json.dumps(growth))
    print('SECONDARY_WINDOW_VERSION_CHANGES',sum(len({r['window_days'] for r in rows})>1 for rows in revisions.values()))
    print('REPEATED_ARM_IDS', [dict(x) for x in db.execute('SELECT arm_id,count(DISTINCT comparison_id) AS comparisons FROM ab_tests.ab_tests GROUP BY arm_id HAVING count(DISTINCT comparison_id)>1')])
    comparisons=json.loads((ROOT/'code/docs/sample_comparison.json').read_text())
    print('SAMPLE_METRIC_DIFFERENCES',json.dumps([{'case_id':r['case_id'],'diffs':r['metric_diffs']} for r in comparisons['cases'] if r['metric_diffs']]))
    with (DATA/'sample_marketing_requests.csv').open() as f:samples={r['case_id']:r for r in csv.DictReader(f)}
    with (DATA/'sample_output.csv').open() as f:outputs=list(csv.DictReader(f))
    supported=0;tested=0;funded_gaps=[];statuses=defaultdict(list)
    for row in outputs:
        r=samples[row['case_id']]
        for m in json.loads(row['decision_metrics_json']):
            for kind in ('primary','secondary'):
                key=kind+':'+m[kind]['status']
                if row['case_id'] not in statuses[key] and len(statuses[key])<2:statuses[key].append(row['case_id'])
            if r['objective']=='net_value' and r['outcome_value_usd'] and 'spend_usd' in m and m.get('qualifying_outcomes') is not None:
                expected=m['qualifying_outcomes']*(float(r['outcome_value_usd'])-float(r['incentive_cost_usd'] or 0))-m['spend_usd'];tested+=1
                supported+=abs(expected-m['primary']['value'])<=.011
        for a in json.loads(row['allocations_json']):
            ds=list(db.execute('SELECT * FROM delivery_report.delivery_report WHERE scope_id=? AND ad_id=? AND delivery_date<=?',(a['scope']['scope_id'],a['ad_variant_id'],r['as_of'])))
            missing=[]
            for d in ds:
                o=db.execute('SELECT * FROM outcome_reports.outcome_reports WHERE delivery_id=? AND event=? AND stage=? AND reported_on<=? ORDER BY reported_on DESC,report_id DESC LIMIT 1',(d['delivery_id'],r['success_event'],'outcome',r['as_of'])).fetchone()
                s=db.execute('SELECT * FROM secondary_reports.secondary_reports WHERE delivery_id=? AND metric=? AND reported_on<=? ORDER BY reported_on DESC,report_id DESC LIMIT 1',(d['delivery_id'],r['secondary_metric'],r['as_of'])).fetchone()
                if not o or o['count'] is None or not s or s['numerator'] is None or s['denominator'] is None or s['denominator']<=0:missing.append(d['delivery_id'])
            if missing:funded_gaps.append({'case_id':r['case_id'],'ad_id':a['ad_variant_id'],'scope_id':a['scope']['scope_id'],'missing':missing})
    print('H3_SAMPLE_NET_VALUE_FORMULA',json.dumps({'tested':tested,'matched':supported}))
    print('C_FUNDED_PAIRS_WITH_MISSING_INPUTS',json.dumps(funded_gaps))
    print('D_SAMPLE_STATUS_EXAMPLES',json.dumps(dict(statuses)))
    print('H6_SEMANTIC_CLASSIFICATION UNVERIFIED; no regex classification offered as Contract truth')
if __name__=='__main__':main()
