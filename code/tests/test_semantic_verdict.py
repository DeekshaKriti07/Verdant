"""Synthetic response controls; these tests never contact a model."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

spec=importlib.util.spec_from_file_location('semantic_accept',Path(__file__).resolve().parents[1]/'evaluation/accept.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def control():
    row={'case_id':'synthetic','rationale':'Verified claim.'}
    result={'case_id':'synthetic','verdict':'PASS','reasons':['Checked source'], 'evidence_ids':['source']}
    trace={'semantic_judge':dict(source='model',result=result,row_sha256=digest(row),model='other/judge',prompt_hash='synthetic-prompt')}
    call=dict(case_id='synthetic',model='other/judge',stage='semantic_judge',prompt_hash='synthetic-prompt',parsed_response_sha256=digest(result),input_tokens=10,output_tokens=10,error_type=None)
    manifest=dict(judge_model='other/judge',bulk_model='first/bulk')
    return row,trace,[call],manifest


def verdict(parts,errors=(),warnings=()):
    return audit.finalize_verdict(*parts,errors,warnings,{'source'})


def test_pass_requires_exact_row_and_real_response_binding():
    parts=control()
    assert verdict(parts)[0]=='PASS'
    changed=deepcopy(parts);changed[0]['rationale']='Unsupported new claim.'
    assert verdict(changed)[0]=='FAIL'
    changed=deepcopy(parts);changed[1]['semantic_judge']['result']['reasons']=['Invented replacement response']
    assert verdict(changed)[0]=='FAIL'
    changed=deepcopy(parts);changed[2].clear()
    assert verdict(changed)[0]=='FAIL'
    changed=deepcopy(parts);changed[2][0]['cache_hit']=True
    assert verdict(changed)[0]=='FAIL'


def test_judge_never_overrules_errors_or_real_review_reasons():
    assert verdict(control(),errors=['cap breach'])[0]=='FAIL'
    parts=control();parts[1]['review_reasons']=['READER_CONFLICT']
    assert verdict(parts)[0]=='WARN'
    assert verdict(control(),warnings=['Deadline feasibility not established'])[0]=='WARN'
    row,_,_,manifest=control()
    assert verdict((row,{},[],manifest))[0]=='WARN'


def test_same_family_and_foreign_evidence_rejected():
    parts=control();parts[3]['bulk_model']='other/bulk'
    assert verdict(parts)[0]=='FAIL'
    parts=control();parts[1]['semantic_judge']['result']['evidence_ids']=['foreign']
    assert verdict(parts)[0]=='FAIL'


def test_transport_binds_parsed_response_to_judgment(tmp_path,monkeypatch):
    """Synthetic transport response, not a live model evaluation."""
    import asyncio
    import csv
    from agent import llm
    from agent.semantic_judge import judge_case
    root=Path(__file__).resolve().parents[2]
    request=next(csv.DictReader((root/'dataset/marketing_requests.csv').open()))
    row={'case_id':request['case_id'],'rationale':'Synthetic test plan, not a submitted row.'}
    config=llm.CallConfig(provider='synthetic',base_url=llm.GROQ_BASE_URL,bulk_model='first/bulk',strong_model='first/strong',judge_model='other/judge',approved=True,enforce_quotas=False,cache_enabled=False,billing_tier='free')
    client=llm.ModelClient(config,tmp_path/'calls.jsonl')
    monkeypatch.setattr(llm,'read_api_key',lambda *args:'synthetic-test-key')
    result={'case_id':request['case_id'],'verdict':'PASS','reasons':['Synthetic check'], 'evidence_ids':[request['case_id']]}
    def synthetic(path,payload):
        assert path=='/chat/completions'
        assert payload['model']=='other/judge'
        return dict(usage=dict(prompt_tokens=10,completion_tokens=10),choices=[{'message':{'content':json.dumps(result)}}])
    monkeypatch.setattr(client,'_request',synthetic)
    node=asyncio.run(judge_case(root,request,row,client))
    call=json.loads(client.ledger.read_text())
    assert call['parsed_response_sha256']==digest(result)
    assert node['row_sha256']==digest(row)
    assert node['prompt_hash']==call['prompt_hash']
    verdict,errors,warnings=audit.finalize_verdict(row,{'semantic_judge':node},[call],{'bulk_model':'first/bulk','judge_model':'other/judge'},[],['Independent semantic judgment was not run for this offline verdict.'],{request['case_id']})
    assert (verdict,errors,warnings)==('PASS',[],[])


def test_malformed_judgment_is_a_failure_not_an_exception():
    row,_,calls,manifest=control()
    for node in ['not an object',{'source':'model','result':'not an object'}]:
        assert verdict((row,{'semantic_judge':node},calls,manifest))[0]=='FAIL'
