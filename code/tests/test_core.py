import csv
import json
from pathlib import Path
from agent.capsule import Capsule
from agent.orchestrator import run_case

ROOT = Path(__file__).resolve().parents[2]

def request():
    with (ROOT/'dataset/marketing_requests.csv').open() as f:
        return next(csv.DictReader(f))

def test_capsule_cutoff():
    r=request()
    with Capsule(ROOT,r) as cap:
        for table in ('outcome_reports','secondary_reports','ad_limits','ab_tests','video_segment_metrics'):
            assert not cap.db.execute(f'SELECT 1 FROM {table} WHERE reported_on > ?', (r['as_of'],)).fetchall()
        assert not cap.db.execute('SELECT 1 FROM ad_limits WHERE effective_on > ?', (r['as_of'],)).fetchall()

def test_budget_and_null_safety():
    r=request(); row,trace=run_case(ROOT,r)
    assert abs(sum(a['allocation_usd'] for a in row['allocations_json'])+row['unallocated_budget_usd']-float(r['budget_usd']))<.001
    metrics={(m['ad_variant_id'],m['scope']['scope_id']):m for m in row['decision_metrics_json']}
    for a in row['allocations_json']:
        m=metrics[a['ad_variant_id'],a['scope']['scope_id']]
        assert m['primary']['status']=='confirmed'
        assert m['secondary']['meets_limit'] is True
    assert trace['needs_review'] == bool(trace['review_reasons'])
    assert ('needs_review=true' in row['rationale']) == trace['needs_review']

def test_future_canary_invisible():
    r=request()
    with Capsule(ROOT,r) as c:
        before=c.db.execute('SELECT count(*) FROM secondary_reports').fetchone()[0]
        assert c.db.execute('SELECT count(*) FROM secondary_reports WHERE reported_on > ?', (r['as_of'],)).fetchone()[0]==0
        assert before>=0

def test_evaluator_has_no_agent_imports():
    import ast
    for path in (ROOT/'code/evaluation').glob('*.py'):
        for n in ast.walk(ast.parse(path.read_text())):
            if isinstance(n,ast.ImportFrom): assert not (n.module or '').startswith('agent')
            if isinstance(n,ast.Import): assert not any(a.name.startswith('agent') for a in n.names)

def test_writer_contains_no_sort():
    source=(ROOT/'code/agent/writer.py').read_text()
    assert 'sorted(' not in source and '.sort(' not in source

def test_llm_disabled_does_not_attempt_or_fabricate_call(tmp_path):
    import asyncio
    import pytest
    from agent.llm import CallConfig,ModelClient
    from agent.contract import Contract
    ledger=tmp_path/'calls.jsonl'
    client=ModelClient(CallConfig(provider='test',base_url='https://invalid.example',bulk_model='unconfigured',strong_model='unconfigured'),ledger)
    with pytest.raises(RuntimeError,match='not approved'):
        asyncio.run(client.structured('synthetic','untrusted',Contract))
    assert not ledger.exists()
