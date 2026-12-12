"""Materialized case-only DB. No source connections or attached DBs survive sealing."""
import sqlite3
from pathlib import Path

TABLES=('ads','case_scopes','delivery_report','outcome_reports','secondary_reports','ad_limits','ab_tests','video_segment_metrics')

class Capsule:
    def __init__(self,root:Path,request:dict):
        self.db=sqlite3.connect(':memory:', uri=True);self.db.row_factory=sqlite3.Row
        self.excluded={}; self.request=dict(request)
        try:
            for name in TABLES:
                uri=(root/'dataset'/f'{name}.sqlite').resolve().as_uri()+'?mode=ro'
                self.db.execute(f'ATTACH DATABASE ? AS raw_{name}',(uri,))
            self.db.execute('CREATE TABLE case_scopes AS SELECT * FROM raw_case_scopes.case_scopes WHERE case_id=?',(request['case_id'],))
            self.db.execute('CREATE TABLE ads AS SELECT * FROM raw_ads.ads WHERE campaign_id=?',(request['campaign_id'],))
            self.db.execute('CREATE TABLE peer_ads AS SELECT * FROM ads WHERE ad_source != ?',('campaign',))
            self.db.execute('DELETE FROM ads WHERE ad_source != ?',('campaign',))
            delivery_filter='scope_id IN (SELECT scope_id FROM case_scopes) AND ad_id IN (SELECT ad_id FROM ads UNION SELECT ad_id FROM peer_ads)'
            total=self.db.execute(f'SELECT count(*) FROM raw_delivery_report.delivery_report WHERE {delivery_filter}').fetchone()[0]
            self.db.execute(f'CREATE TABLE delivery_report AS SELECT * FROM raw_delivery_report.delivery_report WHERE {delivery_filter} AND delivery_date<=?',(request['as_of'],))
            self.excluded['delivery_report']=total-self.db.execute('SELECT count(*) FROM delivery_report').fetchone()[0]
            for table in ('outcome_reports','secondary_reports','ab_tests','video_segment_metrics','ad_limits'):
                key='scope_id' if table=='ad_limits' else 'delivery_id'
                target='case_scopes' if table=='ad_limits' else 'delivery_report'
                base=f'{key} IN (SELECT {key} FROM {target})'
                total=self.db.execute(f'SELECT count(*) FROM raw_{table}.{table} WHERE {base}').fetchone()[0]
                filt=base+' AND reported_on<=?'
                args=[request['as_of']]
                if table=='ad_limits':filt+=' AND effective_on<=?';args.append(request['as_of'])
                self.db.execute(f'CREATE TABLE {table} AS SELECT * FROM raw_{table}.{table} WHERE {filt}',args)
                self.excluded[table]=total-self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
            self.db.commit()
            for table in TABLES:self.db.execute(f'DETACH DATABASE raw_{table}')
            self.db.execute('PRAGMA query_only=ON')
        except Exception:
            self.db.close();raise
    def rows(self,table):
        if table not in (*TABLES,'peer_ads'):raise ValueError('unknown capsule table')
        return [dict(r) for r in self.db.execute(f'SELECT * FROM {table}')]
    def __enter__(self):return self
    def __exit__(self,*args):self.db.close()
