from datetime import datetime, timedelta, timezone
import json

import pytest

from agent.governor import BudgetPause, TokenGovernor


def limits():
    return {'model': {'daily_tokens': 3000, 'daily_requests': 2,
                      'tokens_per_minute': 3000, 'requests_per_minute': 2,
                      'reset_at': (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}}


def test_daily_ledger_survives_sessions(tmp_path):
    path=tmp_path/'quota.json'
    config=limits()
    payload={'messages': [], 'max_completion_tokens': 100}
    a=TokenGovernor(path,config)
    assert a.reserve('model',payload)==0
    b=TokenGovernor(path,config)
    assert b.reserve('model',payload)==0
    with pytest.raises(BudgetPause,match='Daily'):
        b.reserve('model',payload)
    assert json.loads(path.read_text())['model']['reserved_requests']==2


def test_missing_limits_block_and_headers_delay(tmp_path):
    a=TokenGovernor(tmp_path/'quota.json',{})
    with pytest.raises(BudgetPause,match='missing'):
        a.reserve('model',{'messages': [], 'max_completion_tokens': 10})
    a=TokenGovernor(tmp_path/'quota.json',limits())
    assert a.reserve('model',{'messages': [], 'max_completion_tokens': 10})==0
    a.observe('model',{'x-ratelimit-remaining-tokens':'0','x-ratelimit-reset-tokens':'2s',
                       'Authorization':'must-never-persist'})
    assert a.reserve('model',{'messages': [], 'max_completion_tokens': 10})==2
    assert 'must-never-persist' not in a.path.read_text()
