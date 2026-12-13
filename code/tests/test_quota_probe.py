"""Synthetic HTTP responses only: probe scope, redaction, and no retries."""
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import urllib.error


PATH = Path(__file__).resolve().parents[1] / 'tools/probe_limits.py'


def setup(tmp_path, monkeypatch):
    spec=importlib.util.spec_from_file_location('quota_probe_test', PATH)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    monkeypatch.setattr(m,'ROOT',tmp_path)
    (tmp_path/'code/config').mkdir(parents=True)
    (tmp_path/'code/prompts').mkdir()
    (tmp_path/'code/config/models.yaml').write_text('provider: groq\nbase_url: https://api.groq.com/openai/v1\nbilling_tier: free\nbulk_model: synthetic/model\n')
    (tmp_path/'code/prompts/quota_probe.v1.txt').write_text('Reply OK.')
    monkeypatch.setattr(m,'read_api_key',lambda *args:'synthetic-private-key')
    return m


def test_dry_run_never_opens_transport(tmp_path,monkeypatch,capsys):
    m=setup(tmp_path,monkeypatch)
    monkeypatch.setattr(m.sys,'argv',['probe_limits.py'])
    monkeypatch.setattr(m.urllib.request,'build_opener',lambda *args: (_ for _ in ()).throw(AssertionError('network forbidden')))
    assert m.main()==0
    assert json.loads(capsys.readouterr().out)['live_requests_made']==0


def test_success_is_one_call_and_never_prints_body_or_key(tmp_path,monkeypatch,capsys):
    m=setup(tmp_path,monkeypatch);calls=[]
    class Response(io.StringIO):
        status=200
        headers={'x-ratelimit-remaining-tokens':'7900','Authorization':'synthetic-private-key'}
    def transport(request,timeout):
        calls.append(request)
        payload=json.loads(request.data)
        assert payload['max_completion_tokens']==64
        return Response(json.dumps({'choices':[{'message':{'content':'private-generated-content'}}], 'usage':{'prompt_tokens':78,'completion_tokens':24,'total_tokens':102,'completion_tokens_details':{'reasoning_tokens':11}}}))
    monkeypatch.setattr(m.sys,'argv',['probe_limits.py','--approve-one-probe'])
    monkeypatch.setattr(m.urllib.request,'build_opener',lambda *args:SimpleNamespace(open=transport))
    assert m.main()==0
    first=json.loads(capsys.readouterr().out)
    assert first['usage']['total_tokens']==102
    assert first['daily_token_remaining'] is None
    assert m.main()==0
    second=capsys.readouterr().out
    assert 'already_reserved_no_new_request' in second
    assert len(calls)==1
    saved=(tmp_path/'code/runs/quota-probe-approval-v1.json').read_text()
    for forbidden in ['synthetic-private-key','private-generated-content']:
        assert forbidden not in saved and forbidden not in second


def test_429_stops_after_one_attempt_and_keeps_unknown_usage(tmp_path,monkeypatch,capsys):
    m=setup(tmp_path,monkeypatch);calls=[]
    def transport(request,timeout):
        calls.append(request)
        raise urllib.error.HTTPError(request.full_url,429,'must not print body',{'Retry-After':'60'},io.BytesIO(b'private response'))
    monkeypatch.setattr(m.sys,'argv',['probe_limits.py','--approve-one-probe'])
    monkeypatch.setattr(m.urllib.request,'build_opener',lambda *args:SimpleNamespace(open=transport))
    assert m.main()==1
    record=json.loads(capsys.readouterr().out)
    assert record['status']=='rate_limited_stopped'
    assert record['usage'] is None and record['quota_headers']['retry-after']=='60'
    assert len(calls)==1
