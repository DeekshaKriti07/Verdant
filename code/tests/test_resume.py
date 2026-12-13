"""An interrupted run must retain completed cases and reject changed inputs."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest


def runner(tmp_path, monkeypatch):
    spec=importlib.util.spec_from_file_location('resume_runner',Path(__file__).resolve().parents[1]/'main.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    monkeypatch.setattr(module,'ROOT',tmp_path)
    (tmp_path/'dataset').mkdir()
    (tmp_path/'dataset/marketing_requests.csv').write_text('case_id,budget_usd\nfirst,100\nsecond,200\n')
    return module


def test_quota_pause_resumes_without_repeating_case(tmp_path,monkeypatch):
    m=runner(tmp_path,monkeypatch);seen=[]
    def produce(root,request,client):
        seen.append(request['case_id'])
        if request['case_id']=='second' and seen.count('second')==1:
            raise m.BudgetPause('fixture quota exhausted')
        return dict(case_id=request['case_id'],allocations_json=[],unallocated_budget_usd=float(request['budget_usd']),decision_metrics_json=[],creative_recommendations_json=[],comparisons_json=[],evidence_refs_json=[],rationale='fixture'),dict(case_id=request['case_id'])
    monkeypatch.setattr(m,'run_case',produce)
    monkeypatch.setattr(m.sys,'argv',['main.py','--no-evaluate'])
    assert m.main()==3
    run=next((tmp_path/'code/runs').iterdir())
    assert (run/'cases/00000.json').is_file()
    assert not (tmp_path/'output.csv').exists()
    monkeypatch.setattr(m.sys,'argv',['main.py','--no-evaluate','--resume-run',run.name])
    assert m.main()==0
    assert seen==['first','second','second']
    manifest=json.loads((run/'manifest.json').read_text())
    assert manifest['spanned_sessions'] is True
    assert manifest['session_count']==2
    assert len(list(csv.DictReader((tmp_path/'output.csv').open())))==2
    with (tmp_path/'dataset/marketing_requests.csv').open('a') as f:f.write('third,300\n')
    with pytest.raises(SystemExit) as failure:m.main()
    assert failure.value.code==2


def test_usage_report_separates_cache_and_live_cost(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('usage_check',Path(__file__).resolve().parents[1]/'tools/usage_report.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    monkeypatch.setattr(m,'ROOT',tmp_path)
    run=tmp_path/'code/runs/fixture';run.mkdir(parents=True)
    (tmp_path/'code/evaluation').mkdir()
    (run/'manifest.json').write_text(json.dumps(dict(run_id='fixture',request_count=2,output_sha256='test-only',session_count=2,spanned_sessions=True)))
    entries=[dict(case_id='first',provider='synthetic',model='fixture',stage='contract',input_tokens=100,output_tokens=20,reasoning_tokens=5,cost_usd=0,list_price_equivalent_usd=.1,error_type=None),dict(case_id='second',provider='synthetic',model='fixture',stage='contract',input_tokens=0,output_tokens=0,reasoning_tokens=0,cost_usd=0,list_price_equivalent_usd=0,cache_hit=True,error_type=None)]
    (run/'calls.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in entries))
    monkeypatch.setattr(m.sys if hasattr(m,'sys') else __import__('sys'),'argv',['usage_report.py','--run-dir',str(run)])
    m.main()
    report=(tmp_path/'code/evaluation/usage_report.md').read_text()
    assert 'Total calls: 1' in report
    assert 'Cache hits (not endpoint calls): 1' in report
    assert 'Total tokens: 120' in report
    assert 'List-price equivalent USD: 0.1' in report
    assert 'Run spanned sessions: true' in report
    assert 'Rows with a successful live model response: 1/2' in report
