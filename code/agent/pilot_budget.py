"""Operator-approved LOCAL caps; never represent them as provider balances."""
from .llm import GROQ_BASE_URL

APPROVED = {'bulk_model':(60000,80),'strong_model':(60000,80),'judge_model':(30000,40)}


def apply_approved_pilot_budget(config, settings, root):
    if config.provider != 'groq' or config.base_url.rstrip('/') != GROQ_BASE_URL or config.billing_tier != 'free':
        raise ValueError('Local pilot approval is limited to Groq Free tier')
    limits = {}
    for role,(tokens,requests) in APPROVED.items():
        model=getattr(config,role)
        if not model:
            raise ValueError('Pilot model role not configured')
        snapshot=settings.get('account_limit_snapshot',{}).get(model,{})
        fields=('tokens_per_minute','requests_per_minute','daily_tokens','daily_requests')
        if any(type(snapshot.get(field)) is not int or snapshot[field] <= 0 for field in fields):
            raise ValueError('Operator account maximum snapshot missing for selected model')
        if tokens > snapshot['daily_tokens'] or requests > snapshot['daily_requests']:
            raise ValueError('Approved local cap exceeds supplied account maximum')
        limits[model]={'daily_tokens':tokens,'daily_requests':requests,
                       'tokens_per_minute':snapshot['tokens_per_minute'],
                       'requests_per_minute':snapshot['requests_per_minute'],
                       'budget_basis':'local_cap_provider_daily_unknown',
                       'budget_id':'operator-approved-pilot-v1',
                       'provider_daily_token_remaining':None,'provider_daily_token_reset_at':None}
    if config.judge_model.split('/')[0] == config.bulk_model.split('/')[0]:
        raise ValueError('Judge must use a different model family')
    return config.model_copy(update={'account_limits':limits,'enforce_quotas':True,'concurrency':1,
                                     'quota_path':str(root/'code/runs/approved-pilot-quota-v1.json'),
                                     'budget_basis':'local_cap_provider_daily_unknown'})
