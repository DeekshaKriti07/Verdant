from pathlib import Path

from PIL import Image

from agent.studio.assets import inspect_asset
from agent.studio.proposals import TestVariable as DesignChoice, proposal
from agent.ledger import Ledger


class TestCapsule:
    __test__ = False
    request = {
        'case_id': 'example', 'question': (
            'Recommend an A/B test. A useful comparison requires at least $27 of media '
            'per arm plus a one-time $6 setup fee. Allow 2 days of delivery and 3 days reporting lag.'
        ),
        'as_of': '2026-12-12', 'decision_deadline': '2026-12-16',
        'objective': 'cost_per_outcome', 'secondary_metric': 'return_rate',
        'secondary_operator': '<=', 'secondary_limit_pct': '8',
    }

    def rows(self, table):
        return {
            'ads': [{'ad_id': 'control', 'ad_copy': 'Shop for boots', 'cta': 'Shop now', 'media_path': 'media/boots.jpg'}],
            'case_scopes': [{'scope_id': 'test', 'region': 'North', 'eligible': 1, 'channel': 'feed'}],
            'delivery_report': [{'scope_id': 'test', 'ad_id': 'control'}],
        }[table]


class StubModel:
    def __init__(self, variable):
        self.variable = variable

    async def structured(self, case_id, prompt, schema, **kwargs):
        assert case_id == 'example'
        assert 'allowed_variables' in prompt
        assert schema is DesignChoice
        return schema(variable=self.variable)


def test_model_choice_cannot_change_cost_or_placement():
    trace = {}
    drafted = proposal(TestCapsule(), [], 60, Ledger(), StubModel('image crop'), model_trace=trace)
    assert drafted['varied'] == ['image crop']
    assert drafted['estimated_cost_usd'] == 60
    assert drafted['available_for_test_usd'] == 60
    assert drafted['fits_budget'] is True
    assert drafted['fits_deadline'] is False
    assert trace['status'] == 'selected'


def test_unavailable_media_choice_falls_back():
    trace = {}
    drafted = proposal(TestCapsule(), [], 59, Ledger(), StubModel('video opening'), model_trace=trace)
    assert drafted['varied'] == ['opening copy']
    assert drafted['fits_budget'] is False
    assert trace['status'] == 'fallback'

    capsule = TestCapsule()
    capsule.request = dict(capsule.request, question=(
        'Propose a test that gives buyers a size cue earlier. Require at least 75 observations per arm.'
    ))
    sized = proposal(capsule, [], 59, Ledger())
    assert 'size cue' in sized['arms'][1]
    assert sized['minimum_observations_per_arm'] == 75
    assert 'both arms reach 75 observations' in sized['decision_rule']



def test_local_image_is_decoded_and_fingerprinted(tmp_path: Path):
    path = tmp_path / 'image.png'
    Image.new('RGB', (16, 24), 'white').save(path)
    result = inspect_asset(path)
    assert result['format'] == 'PNG'
    assert result['size'] == [16, 24]
    assert len(result['sha256']) == 64
    assert inspect_asset(tmp_path / 'missing.png') is None
