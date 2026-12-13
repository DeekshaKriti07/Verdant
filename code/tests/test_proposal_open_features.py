"""Verify request-grounded features beyond a fixed cue vocabulary."""
from agent.studio.proposal_draft import TestDraft as Draft,verify,fixed_labels


def context_and_draft():
    quote='Review documented coverage before checkout.'
    replacement='Read coverage exclusions before checkout.'
    context={'question':'Propose a test of the warranty disclosure.',
             'control':{'ad_id':'ad_synthetic','ad_copy':quote,'cta':'Learn more','media_path':'media/synthetic.png'},
             'media_card':{'on_screen_text':None},'objective':'cost_per_outcome',
             'secondary_metric':'return_rate','secondary_operator':'<=','secondary_limit_pct':'10'}
    draft=Draft(arms=['Control ad_synthetic',f'ad_synthetic: replace “{quote}” with “{replacement}”'],
                named_element='warranty disclosure',axis='copy',varied=['warranty disclosure'],
                held_fixed=fixed_labels('copy'),source_quote=quote,replacement_text=replacement,
                decision_rule='Switch only for lower cost_per_outcome with return_rate <= 10 after closed observations.')
    return context,draft


def test_specific_new_phrase_does_not_require_fixed_vocabulary():
    context,draft=context_and_draft()
    assert verify(draft,context)==[]
    context['question']='Draft a comparison of the eligibility clarification.'
    draft.named_element='eligibility clarification';draft.varied=[draft.named_element]
    assert verify(draft,context)==[]


def test_open_phrase_does_not_waive_existing_grounding_or_control_checks():
    context,draft=context_and_draft()
    draft.named_element='new comparison';draft.varied=[draft.named_element]
    context['question']='Propose a new comparison.'
    assert 'named_element is not a named question element' in verify(draft,context)
    context,draft=context_and_draft()
    draft.arms[1]=draft.arms[1].replace('ad_synthetic','ad_foreign')
    assert any('foreign' in error or 'real control' in error for error in verify(draft,context))
    context,draft=context_and_draft()
    draft.varied.append('another element')
    assert 'varied must contain exactly named_element' in verify(draft,context)
    context,draft=context_and_draft()
    draft.source_quote='Invented quotation'
    assert any('source_quote' in error for error in verify(draft,context))


def test_real_quote_does_not_legitimize_generic_replacement():
    context,draft=context_and_draft()
    draft.replacement_text='Lead with the requested product or action cue.'
    draft.arms[1]=f'ad_synthetic: replace “{draft.source_quote}” with “{draft.replacement_text}”'
    assert 'treatment replacement is generic or a placeholder' in verify(draft,context)
