import csv
from pathlib import Path
from agent import orchestrator
from agent.contract_assist import Comparison
from agent.routing import needs_model

ROOT = Path(__file__).resolve().parents[2]
REQUESTS = list(csv.DictReader(open(ROOT / 'dataset/marketing_requests.csv', encoding='utf-8')))


class Client:
    def __init__(self, tmp):
        self.ledger = tmp / 'calls.jsonl'
    def append_record(self, path, entry):
        pass


def run(monkeypatch, tmp_path, request, status):
    async def reader(*args, **kwargs):
        return Comparison({}, {'x': '1'}, status, [])
    monkeypatch.setattr(orchestrator, 'compare_contract', reader)
    monkeypatch.setattr(orchestrator, 'proposal', lambda *a, **k: None)
    monkeypatch.setattr(orchestrator, 'creative', lambda *a, **k: ([], []))
    return orchestrator.run_case(ROOT, request, Client(tmp_path))[0]


def funded_case(objective):
    for r in REQUESTS:
        if r['objective'] == objective and orchestrator.run_case(ROOT, r)[0]['allocations_json']:
            return r
    raise AssertionError('no funded case')


def test_model_failure_keeps_the_rule_based_allocation(monkeypatch, tmp_path):
    for objective in ('cost_per_outcome', 'net_value'):
        r = funded_case(objective)
        base = orchestrator.run_case(ROOT, r)[0]['allocations_json']
        assert run(monkeypatch, tmp_path, r, 'unavailable')['allocations_json'] == base


def test_disagreement_holds_money_only_when_terms_matter(monkeypatch, tmp_path):
    cost, net = funded_case('cost_per_outcome'), funded_case('net_value')
    assert run(monkeypatch, tmp_path, cost, 'disagree')['allocations_json']
    assert run(monkeypatch, tmp_path, net, 'disagree')['allocations_json'] == []


def test_routing_skips_plain_requests():
    assert needs_model({'objective': 'net_value', 'question': ''})
    assert needs_model({'objective': 'cost_per_outcome', 'question': 'Propose a test.'})
    assert not needs_model({'objective': 'cost_per_outcome', 'question': 'Where should the budget go?'})
