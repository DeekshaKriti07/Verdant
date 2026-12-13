"""The operator's pilot approval is a total LOCAL cap, not a provider reset."""
from copy import deepcopy
from pathlib import Path

import pytest

from agent.governor import BudgetPause,TokenGovernor
from agent.llm import CallConfig,GROQ_BASE_URL
from agent.pilot_budget import apply_approved_pilot_budget


def policy(tmp_path):
    cfg=CallConfig(provider='groq',base_url=GROQ_BASE_URL,billing_tier='free',bulk_model='first/bulk',strong_model='first/strong',judge_model='other/judge')
    snapshot={'tokens_per_minute':8000,'requests_per_minute':30,'daily_tokens':200000,'daily_requests':1000}
    settings={'account_limit_snapshot':{model:deepcopy(snapshot) for model in [cfg.bulk_model,cfg.strong_model,cfg.judge_model]}}
    return cfg,settings


def test_caps_are_local_approved_totals_with_no_invented_daily_reset(tmp_path):
    cfg,settings=policy(tmp_path)
    result=apply_approved_pilot_budget(cfg,settings,tmp_path)
    assert result.budget_basis=='local_cap_provider_daily_unknown'
    assert [result.account_limits[m]['daily_tokens'] for m in (cfg.bulk_model,cfg.strong_model,cfg.judge_model)]==[60000,60000,30000]
    assert result.concurrency==1 and result.enforce_quotas
    assert all(l['provider_daily_token_remaining'] is None and 'reset_at' not in l for l in result.account_limits.values())
    governor=TokenGovernor(Path(result.quota_path),result.account_limits)
    assert governor.reserve(cfg.bulk_model,{'messages':[],'max_completion_tokens':10})==0


def test_local_cap_survives_sessions_and_cannot_reset_under_new_approval_id(tmp_path):
    limit={'daily_tokens':1000,'daily_requests':1,'tokens_per_minute':8000,'requests_per_minute':30,
           'budget_basis':'local_cap_provider_daily_unknown','budget_id':'synthetic-original'}
    path=tmp_path/'quota.json';payload={'messages':[],'max_completion_tokens':10}
    assert TokenGovernor(path,{'synthetic':limit}).reserve('synthetic',payload)==0
    with pytest.raises(BudgetPause,match='Local'):
        TokenGovernor(path,{'synthetic':limit}).reserve('synthetic',payload)
    changed={**limit,'budget_id':'synthetic-replacement'}
    with pytest.raises(BudgetPause,match='replace'):
        TokenGovernor(path,{'synthetic':changed}).reserve('synthetic',payload)


def test_pilot_policy_rejects_missing_account_maxima_and_nonfree_plan(tmp_path):
    cfg,settings=policy(tmp_path)
    with pytest.raises(ValueError,match='snapshot'):apply_approved_pilot_budget(cfg,{},tmp_path)
    with pytest.raises(ValueError,match='Free'):
        apply_approved_pilot_budget(cfg.model_copy(update={'billing_tier':'paid'}),settings,tmp_path)
