"""Synthetic pilot integration: no model calls and no scored output edits."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent.contract_assist import Comparison
from agent.governor import BudgetPause


def test_same_command_resumes_pilot_without_repeating_completed_case(tmp_path,monkeypatch,capsys):
    path=Path(__file__).resolve().parents[1]/'tools/contract_study.py'
    spec=importlib.util.spec_from_file_location('synthetic_pilot_driver',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    monkeypatch.setattr(m,'ROOT',tmp_path)
    (tmp_path/'code/config').mkdir(parents=True)
    (tmp_path/'code/config/models.yaml').write_text('''provider: groq
base_url: https://api.groq.com/openai/v1
billing_tier: free
bulk_model: first/bulk
adjudication_model: first/strong
judge_model: other/judge
vision_model: other/vision
concurrency: 1
list_prices:
  first/bulk: {input: 0.1, output: 0.2}
  first/strong: {input: 0.1, output: 0.2}
  other/judge: {input: 0.1, output: 0.2}
account_limit_snapshot:
  first/bulk: {tokens_per_minute: 8000, requests_per_minute: 30, daily_tokens: 200000, daily_requests: 1000}
  first/strong: {tokens_per_minute: 8000, requests_per_minute: 30, daily_tokens: 200000, daily_requests: 1000}
  other/judge: {tokens_per_minute: 8000, requests_per_minute: 30, daily_tokens: 200000, daily_requests: 1000}
''')
    requests=[{'case_id':name,'campaign_id':'synthetic','budget_usd':'10'} for name in ['synthetic_one','synthetic_two']]
    monkeypatch.setattr(m,'cohort',lambda name:requests)
    monkeypatch.setattr(m,'read_briefs',lambda root:{})
    monkeypatch.setattr(m,'read_api_key',lambda *args:'synthetic-key')
    monkeypatch.setattr(m,'estimate',lambda *args:{'live_requests_made':0})
    monkeypatch.setattr(m,'study_identity',lambda root,rows,controls,policy:dict(rows=rows,policy=policy))
    monkeypatch.setattr(m,'ModelClient',lambda config,ledger:SimpleNamespace(config=config,ledger=ledger))
    class SyntheticCapsule:
        def __init__(self,root,request):self.request=request
        def __enter__(self):return self
        def __exit__(self,*args):pass
    monkeypatch.setattr(m,'Capsule',SyntheticCapsule)
    seen=[]
    async def compare(client,cap,brief):
        case=cap.request['case_id'];seen.append(case)
        if case=='synthetic_two' and seen.count(case)==1:raise BudgetPause('synthetic quota pause')
        return Comparison({}, {}, 'agree', [])
    monkeypatch.setattr(m,'compare_contract',compare)
    monkeypatch.setattr(m.sys,'argv',['contract_study.py','--cohort','pilot','--approve-live','--use-approved-local-budget'])
    assert m.main()==3
    assert '"status": "quota_paused"' in capsys.readouterr().out
    pointer=tmp_path/'code/runs/approved-pilot-study-v1.json'
    run=tmp_path/'code/runs'/json.loads(pointer.read_text())['run_id']
    assert len((run/'comparison.jsonl').read_text().splitlines())==1
    assert m.main()==0
    assert seen==['synthetic_one','synthetic_two','synthetic_two']
    report=json.loads((run/'agreement.json').read_text())
    assert report['cases']==2 and report['session_count']==2
    assert report['ledger_totals']['attempts']==0
    assert report['provider_daily_token_remaining'] is None
    assert not (tmp_path/'output.csv').exists()
    assert not (tmp_path/'code/runs/latest.json').exists()


def test_local_pilot_approval_cannot_expand_to_full_cohort(monkeypatch):
    path=Path(__file__).resolve().parents[1]/'tools/contract_study.py'
    spec=importlib.util.spec_from_file_location('synthetic_pilot_scope',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    monkeypatch.setattr(m.sys,'argv',['contract_study.py','--cohort','samples','--approve-live','--approve-full-cohort','--use-approved-local-budget'])
    monkeypatch.setattr(m,'read_api_key',lambda *args:pytest.fail('must reject before key access'))
    with pytest.raises(SystemExit) as failure:m.main()
    assert failure.value.code==2
