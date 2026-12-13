import asyncio
import json
from pathlib import Path
from unittest.mock import Mock

from agent.capsule import Capsule
from agent.contract_assist import compare_contract
from agent.llm import CallConfig, GROQ_BASE_URL, ModelClient


def test_two_step_contract_and_reasoning_ledger(tmp_path, monkeypatch):
    import csv
    root = Path(__file__).resolve().parents[2]
    with (root / 'dataset/marketing_requests.csv').open(newline='') as f:
        request = next(row for row in csv.DictReader(f) if row['case_id'] == 'case_36')
    monkeypatch.setenv('GROQ_API_KEY', 'fixture-only')
    client = ModelClient(CallConfig(provider='groq', base_url=GROQ_BASE_URL,
                                    bulk_model='bulk-test', strong_model='strong-test',
                                    approved=True, enforce_quotas=False, cache_enabled=False, billing_tier='free'), tmp_path / 'calls.jsonl')
    source = {'function': {'name': 'read_evidence', 'arguments': '{"source_ids":["case_36"]}'}}
    quote = 'The signed contribution terms published and effective on 2026-12-15 are $22 per qualifying unit for ad_09 and $25 for ad_11.'
    assert quote in request['question']
    clause = {'field': 'net_contribution_per_unit.ad_09', 'value': '22.00', 'source_id': 'case_36', 'quote': quote}

    def response(message):
        return {'choices': [{'message': message}], 'usage': {
            'prompt_tokens': 20, 'completion_tokens': 10,
            'completion_tokens_details': {'reasoning_tokens': 3},
        }}

    call = Mock(side_effect=[
        response({'tool_calls': [source]}),
        response({'content': json.dumps({'clauses': [clause]})}),
        response({'tool_calls': [source]}),
        response({'content': json.dumps({'clauses': [dict(clause, quote='invented')]})}),
    ])
    monkeypatch.setattr(client, '_request', call)
    with Capsule(root, request) as capsule:
        result = asyncio.run(compare_contract(client, capsule, None))
        invalid = asyncio.run(compare_contract(client, capsule, None))
    assert result.status == 'disagree'
    assert result.model == {'net_contribution_per_unit.ad_09': '22'}
    assert result.verified_clauses == [clause]
    assert result.differences() == [{'field': 'net_contribution_per_unit.ad_11', 'deterministic': '25', 'model': None}]
    assert invalid.status == 'unavailable' and invalid.model == {}
    retrieval, extraction = [c.args[1] for c in call.call_args_list[:2]]
    assert 'tools' in retrieval and 'response_format' not in retrieval
    assert 'tools' not in extraction and extraction['response_format']['json_schema']['strict']
    ledger = [json.loads(line) for line in client.ledger.read_text().splitlines()]
    assert all(row['reasoning_tokens'] == 3 and row['output_tokens'] == 10 and row['cost_usd'] == 0 for row in ledger)
