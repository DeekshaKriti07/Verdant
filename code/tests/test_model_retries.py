import asyncio
from datetime import datetime, timezone
import io
import json
from unittest.mock import AsyncMock, Mock
from urllib.error import HTTPError, URLError

import pytest
from pydantic import ValidationError

from agent import llm
from agent.schemas import Schema


class Result(Schema):
    status: str


def client_for(tmp_path, monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'mock-secret')
    config = llm.CallConfig(
        provider='groq', base_url=llm.GROQ_BASE_URL, bulk_model='fixture-bulk',
        strong_model='fixture-strong', approved=True, enforce_quotas=False,
    )
    return llm.ModelClient(config, tmp_path / 'calls.jsonl')


def valid_response():
    return {'choices': [{'message': {'content': '{"status":"ok"}'}}]}


def test_retry_after_and_timeout(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    error = HTTPError('https://fixture.invalid', 429, 'mock-secret',
                      {'Retry-After': '7'}, io.BytesIO(b'private-response'))
    call = Mock(side_effect=[error, URLError(TimeoutError('private-timeout')), valid_response()])
    sleep = AsyncMock()
    monkeypatch.setattr(client, '_request', call)
    monkeypatch.setattr(llm.asyncio, 'sleep', sleep)
    monkeypatch.setattr(llm.random, 'random', lambda: .5)
    assert asyncio.run(client.structured('fixture', 'private-prompt', Result)).status == 'ok'
    assert [a.args[0] for a in sleep.await_args_list] == [7, 2.125]
    assert [a.args[1]['model'] for a in call.call_args_list] == ['fixture-bulk'] * 3
    failure_log = client.failure_log.read_text()
    records = [json.loads(line) for line in failure_log.splitlines()]
    assert [(r['error_type'], r['retry_delay_seconds']) for r in records] == [
        ('rate_limit', 7), ('timeout', 2.125),
    ]
    assert len(client.ledger.read_text().splitlines()) == 3
    for private in ('mock-secret', 'private-response', 'private-timeout', 'private-prompt'):
        assert private not in failure_log + client.ledger.read_text()


def test_http_date_retry_after():
    now = datetime(2026, 12, 12, 18, tzinfo=timezone.utc)
    assert llm.retry_after_seconds('Sat, 12 Dec 2026 18:00:09 GMT', now) == 9
    assert llm.retry_after_seconds('Sat, 12 Dec 2026 17:00:00 GMT', now) == 0
    assert llm.retry_after_seconds('invalid', now) is None


def test_forbidden_response_is_not_retried(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    error = HTTPError('https://fixture.invalid', 403, 'private-response', {}, io.BytesIO())
    call = Mock(side_effect=error)
    sleep = AsyncMock()
    monkeypatch.setattr(client, '_request', call)
    monkeypatch.setattr(llm.asyncio, 'sleep', sleep)
    with pytest.raises(RuntimeError, match='review required'):
        asyncio.run(client.structured('fixture', 'private-prompt', Result))
    assert call.call_count == 1 and sleep.await_count == 0
    assert json.loads(client.failure_log.read_text())['will_retry'] is False


def test_retry_limit(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    call = Mock(side_effect=TimeoutError)
    monkeypatch.setattr(client, '_request', call)
    sleep = AsyncMock()
    monkeypatch.setattr(llm.asyncio, 'sleep', sleep)
    with pytest.raises(RuntimeError, match='review required'):
        asyncio.run(client.structured('fixture', 'private-prompt', Result))
    assert call.call_count == 4 and sleep.await_count == 3
    records = [json.loads(line) for line in client.failure_log.read_text().splitlines()]
    assert records[-1]['will_retry'] is False and records[-1]['retry_delay_seconds'] is None


def test_concurrency_is_capped_at_two(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    active = peak = 0

    async def fake_to_thread(*args):
        nonlocal active, peak
        active += 1
        peak = max(active, peak)
        await asyncio.sleep(0)
        active -= 1
        return valid_response()

    async def concurrent_calls():
        await asyncio.gather(*(client.structured(str(i), 'prompt', Result) for i in range(6)))

    monkeypatch.setattr(llm.asyncio, 'to_thread', fake_to_thread)
    asyncio.run(concurrent_calls())
    assert peak == 2
    with pytest.raises(ValidationError):
        llm.CallConfig(provider='groq', base_url=llm.GROQ_BASE_URL,
                       bulk_model='fixture', strong_model='fixture', concurrency=3)
