from pathlib import Path
import json

from PIL import Image

from agent.studio.assets import inspect_asset
from agent.studio.proposals import proposal
from agent.studio.proposal_draft import TestDraft as Draft, verify, fixed_labels
from agent.ledger import Ledger


class TestCapsule:
    __test__ = False
    request = {
        'case_id': 'example',
        'question': (
            'Draft a test of the verification sentence. A comparison requires $27 of media '
            'per arm plus a one-time $6 setup fee. Allow 2 days of delivery and 3 days reporting lag.'
        ),
        'as_of': '2026-12-12', 'decision_deadline': '2026-12-16',
        'objective': 'cost_per_outcome', 'secondary_metric': 'return_rate',
        'secondary_operator': '<=', 'secondary_limit_pct': '8',
    }

    def rows(self, table):
        return {
            'ads': [{'ad_id': 'ad_control', 'ad_copy': 'Review the result. Check the output before you publish.',
                     'cta': 'Try now', 'media_path': 'media/control.jpg'}],
            'case_scopes': [{'scope_id': 'scope_test', 'region': 'North', 'eligible': 1, 'channel': 'feed'}],
            'delivery_report': [{'scope_id': 'scope_test', 'ad_id': 'ad_control', 'delivery_id': 'd'}],
            'video_segment_metrics': [],
        }[table]


def valid_draft():
    return {
        'arms': ['ad_control unchanged control',
                 'ad_control: replace “Check the output” with “Verify the expected result before publishing”'],
        'named_element': 'verification sentence', 'axis': 'copy', 'varied': ['verification sentence'],
        'held_fixed': fixed_labels('copy'), 'source_quote': 'Check the output',
        'replacement_text': 'Verify the expected result before publishing',
        'decision_rule': 'After both observations settle, choose lower cost_per_outcome only with return_rate <= 8 percent.',
    }


class StubModel:
    def __init__(self, answers):
        self.answers = iter(answers)
        self.prompts = []

    async def structured(self, case_id, prompt, schema, **kwargs):
        assert case_id == 'example' and schema is Draft
        assert kwargs['model'] == 'configured-cheap'
        self.prompts.append(json.loads(prompt))
        return schema.model_validate(next(self.answers))

    class config:
        bulk_model = 'configured-cheap'


def test_grounded_model_draft_preserves_code_computed_costs():
    bad = dict(valid_draft(), source_quote='Invented quotation')
    client = StubModel([bad, valid_draft()])
    trace = {}
    result = proposal(TestCapsule(), [], 60, Ledger(), client, model_trace=trace)
    assert result['arms'] == valid_draft()['arms']
    assert result['varied'] == ['opening copy']
    assert result['named_element'] == 'verification sentence'
    assert (result['estimated_cost_usd'], result['available_for_test_usd']) == (60, 60)
    assert result['fits_budget'] is True and result['fits_deadline'] is False
    assert trace['attempts'] == 2 and trace['rejection_count'] == 1 and trace['status'] == 'selected'
    assert 'source_quote' in ' '.join(client.prompts[1]['repair_errors'])


def test_rejected_draft_and_no_model_are_explicit_review():
    bad = dict(valid_draft(), arms=['ad_foreign control', 'ad_foreign edit'])
    trace = {}
    proposal_row = proposal(TestCapsule(), [], 59, Ledger(), StubModel([bad, bad]), model_trace=trace)
    assert trace['rejection_count'] == 2 and trace['attempts'] == 2
    assert trace['needs_review'] == 'MODEL_DRAFT_INVALID_AFTER_REPAIR'
    assert 'needs_review=' in proposal_row['finding']
    assert proposal_row['fits_budget'] is False
    fallback = proposal(TestCapsule(), [], 59, Ledger())
    assert 'MODEL_UNAVAILABLE' in fallback['finding']
    assert 'Lead with the requested' not in json.dumps(fallback)


def test_verifier_rejects_question_copy_and_wrong_metric():
    context = {
        'control': TestCapsule().rows('ads')[0], **TestCapsule.request,
        'media_card': {'on_screen_text': None},
    }
    bad = valid_draft()
    bad['arms'][1] += ' ' + ' '.join(TestCapsule.request['question'].split()[:9])
    bad['decision_rule'] = 'Switch on clicks with return_rate <= 9.'
    errors = verify(Draft.model_validate(bad), context)
    assert 'generated text copies eight question words' in errors
    assert 'decision_rule missing real secondary threshold' in errors
    assert 'decision_rule missing real objective' in errors


def test_local_image_is_decoded_and_fingerprinted(tmp_path: Path):
    path = tmp_path / 'image.png'
    Image.new('RGB', (16, 24), 'white').save(path)
    result = inspect_asset(path)
    assert result['format'] == 'PNG' and result['size'] == [16, 24]
    assert len(result['sha256']) == 64
    assert inspect_asset(tmp_path / 'missing.png') is None
