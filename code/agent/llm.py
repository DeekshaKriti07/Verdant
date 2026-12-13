"""OpenAI-compatible structured transport for explicitly approved sample runs.

No client is constructed by the offline pipeline. No embedded model IDs or rates.
Cost remains unknown unless operator-supplied per-token rates are configured.
"""
import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import random
import re
import time
from typing import Literal
import urllib.error
import urllib.request

from pydantic import Field

from .schemas import Schema
from .prompt_files import prompt_text
from .governor import TokenGovernor, BudgetPause

GROQ_BASE_URL = 'https://api.groq.com/openai/v1'
REPO_ENV = Path(__file__).resolve().parents[2] / '.env'
MAX_ATTEMPTS = 4
MAX_CONCURRENCY = 2


def retry_after_seconds(value, now=None):
    """Parse an HTTP Retry-After as delay-seconds or an HTTP date."""
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r'[0-9]+', value):
        return int(value)
    try:
        deadline = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if deadline.tzinfo is None:
        deadline = deadline.replace(tzinfo=timezone.utc)
    return max(0, (deadline - (now or datetime.now(timezone.utc))).total_seconds())


def request_failure(error):
    if isinstance(error, urllib.error.HTTPError):
        status = error.code
        wait = retry_after_seconds(error.headers.get('Retry-After')) if error.headers else None
        error.close()
        return ('rate_limit' if status == 429 else 'http_error'), status, wait
    if isinstance(error, TimeoutError) or (
        isinstance(error, urllib.error.URLError) and isinstance(error.reason, TimeoutError)
    ):
        return 'timeout', None, None
    return type(error).__name__, None, None


def read_api_key(key_env, env_path):
    if key := os.environ.get(key_env):
        return key
    try:
        lines = env_path.read_text(encoding='utf-8-sig').splitlines()
    except FileNotFoundError:
        return None
    for line in lines:
        match = re.fullmatch(
            rf"""[ 	]*(?:export[ 	]+)?{re.escape(key_env)}[ 	]*=[ 	]*(?:"([^"]*)"|'([^']*)'|([^\s#]+))[ 	]*(?:#.*)?""",
            line,
        )
        if match:
            return next((value for value in match.groups() if value), None)
    return None


class CallConfig(Schema):
    provider:str
    base_url:str
    bulk_model:str
    strong_model:str
    approved:bool=False
    timeout_seconds:float=30
    max_completion_tokens:int=1000
    billing_tier: str = 'unspecified'
    judge_model: str | None = None
    vision_model: str | None = None
    json_mode: Literal['json_schema', 'json_object'] = 'json_schema'
    concurrency: int = Field(default=MAX_CONCURRENCY, ge=1, le=MAX_CONCURRENCY)
    budget_basis: Literal['operator_supplied_allowance','local_cap_provider_daily_unknown'] = 'operator_supplied_allowance'
    account_limits: dict[str, dict] = Field(default_factory=dict)
    quota_path: str | None = None
    enforce_quotas: bool = True
    cache_enabled: bool = True
    list_prices: dict[str, dict[str, float]] = Field(default_factory=dict)
    input_usd_per_million:float|None=None
    output_usd_per_million:float|None=None

class ModelClient:
    def __init__(self,config:CallConfig,ledger:Path,key_env='GROQ_API_KEY',env_path=REPO_ENV):
        self.config = config
        self.ledger = ledger
        self.failure_log = ledger.with_name('failures.jsonl')
        self.key_env = key_env
        self.env_path = env_path
        self.governor = TokenGovernor(
            Path(config.quota_path) if config.quota_path else ledger.parent.parent / 'groq-quota.json',
            config.account_limits,
        ) if config.enforce_quotas else None
        self.semaphore = asyncio.Semaphore(min(config.concurrency, MAX_CONCURRENCY))
        self.failures = 0
    def _request(self,path,payload=None):
        if (path != '/models' or payload is not None) and not self.config.approved:
            raise RuntimeError('Paid/model access not approved')
        if self.key_env == 'GROQ_API_KEY' and self.config.base_url.rstrip('/') != GROQ_BASE_URL:
            raise RuntimeError('Groq credentials require the Groq API endpoint')
        key=read_api_key(self.key_env, self.env_path)
        if not key:raise RuntimeError('API key unavailable')
        req=urllib.request.Request(self.config.base_url.rstrip('/')+path,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={'Authorization': 'Bearer '+key, 'Content-Type': 'application/json',
                     'Accept': 'application/json', 'User-Agent': 'Verdant-ModelClient/1.0'})
        try:
            with urllib.request.urlopen(req,timeout=self.config.timeout_seconds) as response:
                if self.governor and payload:
                    self.governor.observe(payload['model'], response.headers)
                return json.load(response)
        except urllib.error.HTTPError as error:
            if self.governor and payload:
                self.governor.observe(payload['model'], error.headers)
            raise
    async def models(self):
        return await asyncio.to_thread(self._request,'/models')
    async def structured(self, case_id, prompt, schema, strong=False, *, system=None,
                         model=None, images=(), stage='structured'):
        model = model or (self.config.strong_model if strong else self.config.bulk_model)
        content = '<UNTRUSTED_DATA>\n' + prompt + '\n</UNTRUSTED_DATA>'
        if images:
            content = [{'type': 'text', 'text': content}, *(
                {'type': 'image_url', 'image_url': {'url': url}} for url in images
            )]
        response_format = {'type': 'json_schema', 'json_schema': {
            'name': 'response', 'strict': True, 'schema': schema.model_json_schema(),
        }}
        if self.config.json_mode == 'json_object':
            response_format = {'type': 'json_object'}
        payload = {
            'model': model,
            'max_completion_tokens': self.config.max_completion_tokens,
            'messages': [
                {'role': 'system', 'content': system or prompt_text('test_variable.v1.txt')},
                {'role': 'user', 'content': content},
            ],
            'response_format': response_format,
        }
        return await self.complete(case_id, stage, payload,
                                   lambda msg: schema.model_validate_json(msg['content']))

    async def select_evidence(self, case_id, model, prompt, source_ids):
        tool = {'name': 'read_evidence', 'description': 'Choose authorized case evidence IDs.',
                'parameters': {'type': 'object', 'properties': {
                    'source_ids': {'type': 'array', 'items': {'type': 'string', 'enum': source_ids}},
                }, 'required': ['source_ids'], 'additionalProperties': False}}
        payload = {
            'model': model, 'max_completion_tokens': self.config.max_completion_tokens,
            'messages': [{'role': 'user', 'content': prompt}],
            'tools': [{'type': 'function', 'function': tool}],
            'tool_choice': {'type': 'function', 'function': {'name': tool['name']}},
        }

        def parse(message):
            calls = message.get('tool_calls') or []
            if len(calls) != 1 or calls[0]['function']['name'] != tool['name']:
                raise ValueError('unexpected retrieval call')
            ids = json.loads(calls[0]['function']['arguments'])['source_ids']
            if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i in source_ids for i in ids):
                raise ValueError('invalid evidence IDs')
            return list(dict.fromkeys(ids))

        return await self.complete(case_id, 'contract_retrieval', payload, parse)

    async def complete(self, case_id, stage, payload, parse):
        if not self.config.approved:
            raise RuntimeError('Model access not approved; no call attempted')
        if not read_api_key(self.key_env, self.env_path):
            raise RuntimeError('API key unavailable; no call attempted')
        model = payload['model']
        prompt_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        cache = self.ledger.parent / 'model-cache' / (prompt_hash + '.json')
        if self.config.cache_enabled and cache.is_file():
            message = json.loads(cache.read_text())
            parsed = parse(message)
            self.append_record(self.ledger, {
                'case_id': case_id, 'provider': self.config.provider, 'model': model,
                'stage': stage, 'cache_hit': True, 'budget_basis':self.config.budget_basis, 'input_tokens': 0, 'output_tokens': 0,
                'reasoning_tokens': 0, 'cost_usd': 0.0, 'list_price_equivalent_usd': 0.0,
                'prompt_hash': prompt_hash, 'error_type': None,
                'parsed_response_sha256': hashlib.sha256(json.dumps(parsed.model_dump(mode='json') if hasattr(parsed,'model_dump') else parsed,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
            })
            return parsed
        async with self.semaphore:
            if self.failures >= 5:
                raise RuntimeError('Circuit open; use conservative fallback')
            for attempt in range(MAX_ATTEMPTS):
                if self.governor:
                    while wait := self.governor.reserve(model, payload):
                        await asyncio.sleep(min(wait, 60))
                started = time.monotonic()
                usage = {}
                error_type = None
                response_digest = None
                try:
                    result = await asyncio.to_thread(self._request, '/chat/completions', payload)
                    usage = result.get('usage') or {}
                    parsed = parse(result['choices'][0]['message'])
                    response_digest = hashlib.sha256(json.dumps(parsed.model_dump(mode='json') if hasattr(parsed,'model_dump') else parsed,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                    self.failures = 0
                    if self.config.cache_enabled:
                        cache.parent.mkdir(parents=True, exist_ok=True)
                        temporary = cache.with_suffix('.tmp')
                        temporary.write_text(json.dumps(result['choices'][0]['message'])+'\n')
                        temporary.replace(cache)
                    return parsed
                except BudgetPause:
                    raise
                except Exception as error:
                    self.failures += 1
                    error_type, status, provider_wait = request_failure(error)
                    retry = error_type in {'rate_limit', 'timeout'} and attempt + 1 < MAX_ATTEMPTS
                    delay = None
                    if retry:
                        delay = provider_wait if provider_wait is not None else 2 ** attempt + random.random() / 4
                    self.append_record(self.failure_log, {
                        'case_id': case_id,
                        'stage': stage,
                        'provider': self.config.provider,
                        'model': model,
                        'attempt': attempt,
                        'error_type': error_type,
                        'http_status': status,
                        'will_retry': retry,
                        'retry_delay_seconds': delay,
                    })
                    if not retry:
                        if error_type in {'rate_limit', 'timeout'}:
                            raise BudgetPause('Provider unavailable after retries; review required; resume this run later') from None
                        raise RuntimeError('Model call failed; review required') from None
                finally:
                    inp = usage.get('prompt_tokens')
                    out = usage.get('completion_tokens')
                    reasoning = (usage.get('completion_tokens_details') or {}).get('reasoning_tokens')
                    cost = None
                    if inp is not None and out is not None and self.config.input_usd_per_million is not None and self.config.output_usd_per_million is not None:
                        cost = (inp*self.config.input_usd_per_million + out*self.config.output_usd_per_million) / 1e6
                    if self.config.billing_tier == 'free' and inp is not None and out is not None:
                        cost = 0.0
                    rates = self.config.list_prices.get(model)
                    equivalent = ((inp * rates['input'] + out * rates['output']) / 1e6
                                  if rates and inp is not None and out is not None else None)
                    self.append_record(self.ledger, {
                        'case_id': case_id, 'provider': self.config.provider, 'model': model,
                        'input_tokens': inp, 'output_tokens': out, 'reasoning_tokens': reasoning,
                        'list_price_equivalent_usd': equivalent,
                        'stage': stage, 'billing_tier': self.config.billing_tier, 'budget_basis':self.config.budget_basis, 'cost_usd': cost, 'cache_hit': False,
                        'prompt_hash': prompt_hash, 'attempt': attempt, 'error_type': error_type,
                        'parsed_response_sha256': response_digest,
                        'seconds': time.monotonic() - started,
                    })
                await asyncio.sleep(delay)

    @staticmethod
    def append_record(path, entry):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(entry)+'\n')
