from copy import deepcopy
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def test_pending_proposal_does_not_claim_a_catalog_edit():
    audit = module('regression_audit', ROOT / 'code/evaluation/accept.py')
    ad = {'ad_copy': 'Actual control copy', 'cta': 'Download', 'media_path': 'media/control.png'}
    scope = {key: 'same' for key in audit.DIMENSIONS}
    scope['eligible'] = 1
    row = {
        'status': 'proposed', 'control_ad_id': 'ad_fixture', 'scope_id': 'scope_fixture',
        'review_reason': 'MODEL_UNAVAILABLE', 'varied': [], 'treatment_overrides': {},
        'named_element': None, 'source_quote': None,
        'arms': ['Control ad_fixture', 'Review required for treatment of ad_fixture'],
        'finding': 'needs_review=MODEL_UNAVAILABLE; proposed treatment is unverified.',
        'decision_rule': 'needs_review=MODEL_UNAVAILABLE. No switching decision authorized pending a verified treatment.',
    }
    args = ({}, {'ad_fixture': ad}, {'scope_fixture': scope},
            {'delivery_fixture': {'ad_id': 'ad_fixture', 'scope_id': 'scope_fixture'}})
    changed, varied, _ = audit.comparison_attributes(row, *args)
    assert changed == varied == set()
    fake = deepcopy(row)
    fake['treatment_overrides'] = {'copy': 'An unsupported new instruction'}
    with pytest.raises(ValueError, match='unverified changes'):
        audit.comparison_attributes(fake, *args)


def test_live_proposal_keeps_catalog_field_and_descriptive_arm_text():
    audit = module('regression_audit_live', ROOT / 'code/evaluation/accept.py')
    row = {
        'status': 'proposed', 'control_ad_id': 'ad_fixture', 'scope_id': 'scope_fixture',
        'varied': ['opening copy'],
        'treatment_overrides': {'copy': 'Check the result before publishing.'},
        'arms': ['ad_fixture control', 'ad_fixture: replace original with Check the result before publishing.'],
    }
    ad = {'ad_copy': 'Original copy', 'cta': 'Download', 'media_path': 'media/control.png'}
    scope = {key: 'same' for key in audit.DIMENSIONS}
    scope['eligible'] = 1
    changed, _, _ = audit.comparison_attributes(row, {}, {'ad_fixture': ad}, {'scope_fixture': scope},
                                              {'d': {'ad_id': 'ad_fixture', 'scope_id': 'scope_fixture'}})
    assert changed == {'copy'}
    row['varied'] = ['image crop']
    with pytest.raises(ValueError, match='disagrees'):
        audit.comparison_attributes(row, {}, {'ad_fixture': ad}, {'scope_fixture': scope},
                                    {'d': {'ad_id': 'ad_fixture', 'scope_id': 'scope_fixture'}})


def test_pipeline_reports_evaluation_failure_without_exception(tmp_path, monkeypatch, capsys):
    main = module('regression_main', ROOT / 'code/main.py')
    (tmp_path / 'dataset').mkdir()
    (tmp_path / 'dataset/marketing_requests.csv').write_text('case_id,budget_usd\nfixture,100\n')
    monkeypatch.setattr(main, 'ROOT', tmp_path)
    monkeypatch.setattr(main.sys, 'argv', ['main.py'])
    row = {
        'case_id': 'fixture', 'allocations_json': [], 'unallocated_budget_usd': 100,
        'decision_metrics_json': [], 'creative_recommendations_json': [],
        'comparisons_json': [], 'evidence_refs_json': [], 'rationale': 'Review required.',
    }
    monkeypatch.setattr(main, 'run_case', lambda *args: (row, {'case_id': 'fixture'}))
    statuses = iter([1, 0])
    monkeypatch.setattr(main.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(returncode=next(statuses)))
    assert main.main() == 1
    assert '"status": "verification_failed"' in capsys.readouterr().out
    assert not (tmp_path / 'code/runs/latest.json').exists()
    assert (tmp_path / 'output.csv').is_file()
