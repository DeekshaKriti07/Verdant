"""Optional, metered semantic judgment. Never changes the plan it judges."""
import hashlib
import json
from typing import Literal

from .capsule import Capsule, TABLES
from .prompt_files import prompt_text
from .schemas import Schema


class SemanticVerdict(Schema):
    case_id: str
    verdict: Literal['PASS', 'WARN', 'FAIL']
    reasons: list[str]
    evidence_ids: list[str]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


async def judge_case(root, request, row, client):
    model = client.config.judge_model
    if not model or model.split('/')[0] == client.config.bulk_model.split('/')[0]:
        raise ValueError('Judge must use a configured different model family')
    with Capsule(root, request) as cap:
        sources = {table: cap.rows(table) for table in TABLES}
    result = await client.structured(
        request['case_id'], json.dumps({'request': request, 'output': row, 'sources': sources}, ensure_ascii=False),
        SemanticVerdict, model=model, stage='semantic_judge',
        system=prompt_text('semantic_judge.v1.txt'),
    )
    if result.case_id != request['case_id']:
        raise ValueError('Judge returned a foreign case identity')
    if not result.reasons or any(not reason.strip() for reason in result.reasons):
        raise ValueError('Judge omitted its specific checks or reasons')
    payload = result.model_dump()
    calls = [json.loads(line) for line in client.ledger.read_text().splitlines()]
    matching = [call for call in calls if call.get('case_id') == request['case_id']
                and call.get('stage') == 'semantic_judge' and call.get('model') == model
                and call.get('error_type') is None and not call.get('cache_hit')
                and call.get('parsed_response_sha256') == digest(payload)]
    if not matching:
        raise ValueError('Judge result lacks a successful metered response')
    call = matching[-1]
    return {'result': payload, 'row_sha256': digest(row), 'prompt_hash': call['prompt_hash'],
            'model': model, 'source': 'model'}
