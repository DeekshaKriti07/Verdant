from agent.ledger import Ledger
from agent.studio.creative import creative


class Capsule:
    def __init__(self, question):
        self.request = {'question': question, 'success_event': 'qualified_download'}

    def rows(self, name):
        return {
            'ads': [{'ad_id': 'ad_fixture', 'ad_copy': 'Compare the documented output before publishing.',
                     'cta': 'Read more', 'media_path': ''}],
            'case_scopes': [{'scope_id': 'scope_fixture', 'eligible': 1, 'region': 'North', 'channel': 'feed'}],
            'delivery_report': [{'delivery_id': 'd_fixture', 'ad_id': 'ad_fixture', 'scope_id': 'scope_fixture'}],
            'video_segment_metrics': [],
        }[name]


def test_budget_question_does_not_get_unsolicited_creative(tmp_path):
    cap = Capsule('Allocate the remaining budget using the eligible placements.')
    outputs, card = creative(tmp_path, cap, [{'ad_variant_id': 'ad_fixture', 'scope': {'scope_id': 'scope_fixture'}}], Ledger())
    assert outputs == [] and card == {}


def test_requested_copy_edit_references_catalog_without_copying_question(tmp_path):
    cap = Capsule('Draft a test of the verification sentence to improve the next review.')
    ledger = Ledger()
    outputs, _ = creative(tmp_path, cap, [{'ad_variant_id': 'ad_fixture', 'scope': {'scope_id': 'scope_fixture'}}], ledger)
    assert len(outputs) == 1
    assert outputs[0]['reference'] == cap.rows('ads')[0]['ad_copy']
    assert cap.request['question'] not in outputs[0]['proposed_change']
    assert 'Review against the request:' not in outputs[0]['proposed_change']
    assert 'ad_fixture' in [entry['source_id'] for entry in ledger.evidence()]


def test_creative_identifies_the_record_behind_its_quote(tmp_path):
    cap=Capsule('Draft a test for the opening copy.')
    ledger=Ledger()
    outputs,_=creative(tmp_path,cap,[{'ad_variant_id':'ad_fixture','scope':{'scope_id':'scope_fixture'}}],ledger)
    assert outputs[0]['source_id']=='ad_fixture'
    assert outputs[0]['reason']
    assert outputs[0]['source_id'] in {entry['source_id'] for entry in ledger.evidence()}


def test_unverified_visual_observation_remains_an_open_review(monkeypatch):
    import csv
    from pathlib import Path
    from agent import orchestrator
    root=Path(__file__).resolve().parents[2]
    request=next(csv.DictReader((root/'dataset/marketing_requests.csv').open()))
    monkeypatch.setattr(orchestrator,'creative',lambda *args:([],{'synthetic':[{'verification':'needs_human_review'}]}))
    row,trace=orchestrator.run_case(root,request)
    assert 'CREATIVE_OBSERVATION_UNVERIFIED' in trace['review_reasons']
    assert trace['needs_review'] and row['rationale'].startswith('[needs_review=true]')
