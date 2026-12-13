"""Code verification for a proposed-test model draft."""
import json
from pathlib import Path
import re
from typing import Literal

from ..schemas import Schema

PROMPT = Path(__file__).resolve().parents[2] / 'prompts/proposed_test.v3.txt'
ELEMENT_WORDS = {'opening', 'shot', 'scene', 'framing', 'composition', 'crop', 'caption',
                 'sentence', 'instruction', 'message', 'wording', 'copy', 'cta', 'headline'}


class TestDraft(Schema):
    arms: list[str]
    named_element: str
    axis: Literal['copy', 'CTA', 'media']
    varied: list[str]
    held_fixed: list[str]
    source_quote: str
    replacement_text: str
    decision_rule: str


def words(text):
    return re.findall(r"\w+", text.casefold())


def fixed_labels(axis):
    result = ['offer', 'audience', 'placement', 'dates', 'equal arm spend']
    result += [label for field, label in (('CTA', 'CTA label'), ('copy', 'copy'), ('media', 'media')) if field != axis]
    return result


def element_words(question):
    return sorted(ELEMENT_WORDS.intersection(words(question)))


def specific_request_element(element):
    # Known single-word axes remain valid. New descriptive phrases are not a closed vocabulary.
    generic = {'a','an','the','of','to','for','and','or','in','on','at','with','from','it','this','that',
               'test','experiment','comparison','creative','element','change','request','question',
               'propose','draft','design','run','specify','short','new','budget','fund','rollout'}
    return bool(ELEMENT_WORDS.intersection(element)) or len(set(element)-generic) >= 2


def verify(draft, context):
    errors = []
    ad = context['control']
    question = context['question']
    qwords = words(question)
    element = words(draft.named_element)
    if (not element or len(element) > 8 or
        not any(qwords[i:i+len(element)] == element for i in range(len(qwords))) or
        not specific_request_element(element)):
        errors.append('named_element is not a named question element')
    if len(element) == 1 and element[0] in {'sentence', 'copy', 'instruction', 'message', 'wording'}:
        errors.append('named_element must include the qualifier from the question')
    if draft.varied != [draft.named_element]:
        errors.append('varied must contain exactly named_element')
    media_words = {'shot', 'scene', 'framing', 'composition', 'crop'}
    if media_words.intersection(element) and draft.axis != 'media':
        errors.append('named visual element requires media axis')
    if {'sentence', 'wording', 'instruction', 'caption', 'headline', 'message', 'copy'}.intersection(element) and draft.axis != 'copy':
        errors.append('named wording element requires copy axis')
    if 'cta' in element and draft.axis != 'CTA':
        errors.append('named CTA requires CTA axis')
    if len(draft.arms) != 2 or draft.arms[0] == draft.arms[1]:
        errors.append('two distinct arms required')
    for arm in draft.arms:
        if not re.search(r'(?<!\w)' + re.escape(ad['ad_id']) + r'(?!\w)', arm):
            errors.append('each arm must identify the real control ad')
        if set(re.findall(r'\bad_[\w-]+', arm)) - {ad['ad_id']}:
            errors.append('foreign or unsupported ad in arm')
    allowed_source = {'copy': ad['ad_copy'] or '', 'CTA': ad['cta'] or '',
                      'media': context['media_card'].get('on_screen_text') or ''}[draft.axis]
    replacement_words = ' '.join(words(draft.replacement_text))
    placeholders = ('requested product','requested cue','requested element','relevant cue',
                    'insert product','insert text','insert copy','placeholder','todo','tbd')
    if any(marker in replacement_words for marker in placeholders):
        errors.append('treatment replacement is generic or a placeholder')
    quote = draft.source_quote
    if len(words(quote)) < 2 or quote not in allowed_source:
        errors.append('source_quote must be a real copy or media-card excerpt')
    if len(draft.arms) == 2 and quote not in draft.arms[1]:
        errors.append('treatment must contain the real source quote')
    if (not draft.replacement_text.strip() or words(draft.replacement_text) == words(quote) or
        len(draft.arms) == 2 and draft.replacement_text not in draft.arms[1]):
        errors.append('treatment must contain a distinct replacement')
    if set(draft.held_fixed) != set(fixed_labels(draft.axis)):
        errors.append('held_fixed changes or omits a fixed factor')
    grams = {tuple(qwords[i:i+8]) for i in range(max(0, len(qwords)-7))}
    for text in [*draft.arms, *draft.varied, *draft.held_fixed, draft.decision_rule]:
        tokens = words(text)
        if any(tuple(tokens[i:i+8]) in grams for i in range(max(0, len(tokens)-7))):
            errors.append('generated text copies eight question words')
            break
    for field in ('objective', 'secondary_metric', 'secondary_operator'):
        if context[field] not in draft.decision_rule:
            errors.append('decision_rule missing real ' + field)
    limit = context['secondary_limit_pct']
    if not re.search(re.escape(context['secondary_operator']) + r'\s*' + re.escape(limit) + r'(?![\d.])', draft.decision_rule):
        errors.append('decision_rule missing real secondary threshold')
    direction = 'lower' if context['objective'] == 'cost_per_outcome' else 'higher'
    if direction not in draft.decision_rule.casefold():
        errors.append('decision_rule missing primary improvement direction')
    if not any(term in draft.decision_rule.casefold() for term in ('settle', 'closed', 'mature')):
        errors.append('decision_rule must wait for settled evidence')
    return list(dict.fromkeys(errors))
