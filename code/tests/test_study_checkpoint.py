"""Study checkpoints preserve real completed tasks without inventing live results."""
import json
from pathlib import Path

import pytest

from agent.governor import BudgetPause
from agent.study_checkpoint import StudyCheckpoint


def test_resume_keeps_completed_stages_and_retries_only_unfinished(tmp_path):
    run=tmp_path/'evidence-fixture'
    study=StudyCheckpoint(run,{'inputs':'fixed'})
    invoked=[]
    def pair():invoked.append('paired');return [{'case_id':'synthetic'},{'source':'synthetic'}]
    def pause():invoked.append('quote-paused');raise BudgetPause('synthetic exhausted quota')
    expected=study.task('paired','synthetic',pair)
    with pytest.raises(BudgetPause):study.task('quote','synthetic/regex_match',pause)
    resumed=StudyCheckpoint(run,{'inputs':'fixed'},resume=True)
    assert resumed.task('paired','synthetic',pair)==expected
    assert resumed.task('quote','synthetic/regex_match',lambda: {'verified':False})=={'verified':False}
    assert resumed.progress()=={'paired':1,'quote':1}
    assert invoked==['paired','quote-paused']
    assert len((run/'sessions.jsonl').read_text().splitlines())==2


def test_changed_identity_and_corrupt_values_refuse_reuse(tmp_path):
    run=tmp_path/'evidence-fixture'
    study=StudyCheckpoint(run,{'inputs':'fixed'})
    study.task('judge','synthetic',lambda:{'faults':[]})
    with pytest.raises(ValueError,match='changed'):
        StudyCheckpoint(run,{'inputs':'different'},resume=True)
    saved=next((run/'completed/judge').glob('*.json'))
    entry=json.loads(saved.read_text());entry['value']['faults']=['invented']
    saved.write_text(json.dumps(entry))
    with pytest.raises(ValueError,match='mismatch'):
        study.task('judge','synthetic',lambda: pytest.fail('must not recompute corrupt evidence'))


def test_failed_task_does_not_become_a_completed_checkpoint(tmp_path):
    study=StudyCheckpoint(tmp_path/'evidence-fixture',{'inputs':'fixed'})
    def fail():raise RuntimeError('synthetic failure')
    with pytest.raises(RuntimeError):study.task('quote','synthetic',fail)
    assert study.progress()=={'quote':0}
    with pytest.raises(ValueError,match='stage'):study.task('../escape','synthetic',lambda:None)


def test_evidence_runner_pauses_cleanly_and_restores_paired_results(tmp_path,monkeypatch):
    """All cases and transport are synthetic; no real model or dataset access."""
    import hashlib
    import importlib.util
    from types import SimpleNamespace
    from agent import capsule, contract_assist, llm, orchestrator, study_checkpoint
    import evaluation.accept as accept
    path=Path(__file__).resolve().parents[2]/'judging_model_evidence.py'
    spec=importlib.util.spec_from_file_location('synthetic_evidence_runner',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    (tmp_path/'code/config').mkdir(parents=True)
    (tmp_path/'code/config/models.yaml').write_text('provider: groq\nbase_url: https://api.groq.com/openai/v1\nbilling_tier: free\nbulk_model: first/bulk\nadjudication_model: first/strong\njudge_model: other/judge\nvision_model: other/vision\nconcurrency: 1\n')
    requests={f'synthetic_{i}':{'case_id':f'synthetic_{i}','campaign_id':'synthetic','objective':'cost_per_outcome'} for i in range(30)}
    seen=[]
    def produce(root,request,client=None):
        case=request['case_id']
        if client is not None:
            seen.append(case)
            if case=='synthetic_1' and seen.count(case)==1:raise BudgetPause('synthetic quota pause')
        creative={'ad_variant_id':'synthetic_ad','element':'synthetic element','source_id':'synthetic_source','reason':'Synthetic test only','proposed_change':'Synthetic draft','reference':'Synthetic reference'}
        digest=hashlib.sha256(json.dumps(creative,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        row=dict(case_id=case,allocations_json=[],unallocated_budget_usd=1,decision_metrics_json=[],creative_recommendations_json=[creative],comparisons_json=[],evidence_refs_json=[],rationale='Synthetic test row')
        trace={'media':{'synthetic':[True]},'provenance':{'comparisons_json':[], 'creative_recommendations_json':[{'source':'deterministic','stage':None,'sha256':digest}]}}
        return row,trace
    monkeypatch.setattr(orchestrator,'run_case',produce)
    monkeypatch.setattr(module,'select_cases',lambda rows:list(requests))
    monkeypatch.setattr(module,'catalogue',lambda root,rows:[(r,dict(r),{}) for r in rows[:5]])
    monkeypatch.setattr(module,'calibration',lambda plans:[('synthetic_0',{},None)]*10+[('synthetic_0',{},fault) for fault in module.FAULTS for _ in range(2)])
    monkeypatch.setattr(module,'planning_estimate',lambda *args:{'synthetic':True})
    monkeypatch.setattr(llm,'read_api_key',lambda *args:'synthetic-test-only')
    monkeypatch.setattr(llm,'ModelClient',lambda config,ledger:SimpleNamespace(config=config,ledger=ledger))
    monkeypatch.setattr(study_checkpoint,'study_identity',lambda root,selected,controls,policy:{'requests':selected,'controls':controls,'policy':policy})
    monkeypatch.setattr(accept,'load_raw',lambda root:{})
    monkeypatch.setattr(accept,'audit_case',lambda *args:([],[]))
    class SyntheticCapsule:
        def __init__(self,root,request):self.request=request
        def __enter__(self):return self
        def __exit__(self,*args):pass
    monkeypatch.setattr(capsule,'Capsule',SyntheticCapsule)
    async def pause_quote(*args,**kwargs):raise BudgetPause('synthetic quote pause')
    monkeypatch.setattr(contract_assist,'compare_contract',pause_quote)
    monkeypatch.setattr(contract_assist,'contract_evidence',lambda *args:({},{}))
    scored=[produce(tmp_path,req)[0] for req in requests.values()]
    manifest={'model_calls':0,'output_sha256':'synthetic-baseline'}
    args=(tmp_path,scored,requests,manifest,[],[],requests)
    report,checks=module.run_evidence(*args,live=True)
    assert report['status']=='quota_paused' and report['progress']=={'paired':1}
    assert all(passed is None for _,passed in checks[-4:])
    resume=Path(report['artifact_dir']).name
    report,checks=module.run_evidence(*args,live=True,resume=resume)
    assert report['status']=='quota_paused'
    assert report['progress']=={'paired':30,'quote':0}
    assert report['session_count']==2 and report['metered_successes']==0
    assert seen.count('synthetic_0')==1 and seen.count('synthetic_1')==2
    assert all(passed is None for _,passed in checks[-4:])
