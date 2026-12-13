from agent.governor import BudgetPause
"""Ground proposed changes in catalog evidence and optional visual review."""
import asyncio
import base64
import io
import json
import subprocess

from PIL import Image

from agent.prompt_files import prompt_text
from ..schemas import Schema
from .assets import decode_frame, inspect_media
from .proposals import TEST
from .proposal_draft import element_words
import re


class FrameReading(Schema):
    frame_index: int
    on_screen_text: str
    proposed_change: str


def read_frames(root, client, request, card):
    frames = card[:2]
    readings = []
    for asset in frames:
        path = (root / 'dataset' / asset['asset'].strip()).resolve()
        if not path.is_relative_to((root / 'dataset/media').resolve()):
            raise ValueError('frame escapes media root')
        data = decode_frame(path, asset['timestamp_ms']) if 'timestamp_ms' in asset else path.read_bytes()
        with Image.open(io.BytesIO(data)) as image:
            image.thumbnail((512, 512))
            encoded = io.BytesIO()
            image.convert('RGB').save(encoded, 'JPEG', quality=75)
        url = 'data:image/jpeg;base64,' + base64.b64encode(encoded.getvalue()).decode()
        # Separate frames so the conservative image reservation can fit an 8K TPM window.
        reading = asyncio.run(client.structured(
            request['case_id'], json.dumps({'question': request['question'], 'frames': [asset]}, ensure_ascii=False),
            FrameReading, model=client.config.vision_model, images=[url], stage='creative',
            system=prompt_text('creative.system.v1.1.txt'),
        ))
        if reading.frame_index != 0 or not reading.proposed_change.strip():
            raise ValueError('invalid single-frame reference')
        card.append({'model_observation': reading.model_dump(), 'asset': asset['asset'],
                     'timestamp_ms': asset.get('timestamp_ms'), 'verification': 'needs_human_review'})
        readings.append((reading,asset))
    return readings


def creative(root, cap, allocations, ledger, client=None, sources=None):
    question = cap.request.get('question', '')
    explicit = bool(TEST.search(question) and element_words(question))
    explicit |= bool(re.search(r'\b(?:create|draft|rewrite|edit|design)\b[^.!?]{0,60}\b(?:creative|caption|headline|video|image)\b', question, re.I))
    if not explicit:
        return [], {}
    ads = {ad['ad_id']: ad for ad in cap.rows('ads')}
    scopes = {s['scope_id']: s for s in cap.rows('case_scopes')}
    deliveries = cap.rows('delivery_report')
    segments = cap.rows('video_segment_metrics')
    request = cap.request
    selected = []
    media = {}
    media_work = (root / 'dataset/media').is_dir()
    candidates = list(allocations)
    if not candidates:
        # A future creative test can be described while current rollout remains withheld.
        candidates = [{'ad_variant_id': d['ad_id'], 'scope': {'scope_id': d['scope_id']}}
                      for d in deliveries if d['ad_id'] in ads
                      and scopes[d['scope_id']]['eligible'] == 1 and ads[d['ad_id']]['media_path']]
        candidates = candidates[:1]
    for allocation in candidates:
        ad_id = allocation['ad_variant_id']
        if ad_id in media:
            continue
        ad = ads[ad_id]
        scope = scopes.get(allocation['scope']['scope_id'], {})
        region = scope.get('region') or scope.get('channel') or allocation['scope']['scope_id']
        delivery_ids = {row['delivery_id'] for row in deliveries if row['ad_id'] == ad_id}
        card = inspect_media(root, ad, delivery_ids, segments, ledger) if media_work else []
        media[ad_id] = card
        reference = ad['ad_copy'] or ad['cta']
        element = 'catalog copy' if ad['ad_copy'] else 'CTA label'
        question = request.get('question', '').split('.', 1)[0].strip()
        change = (f'For {region}, test a shorter opening for “{reference}” against this control; '
                  f'compare {request.get("success_event", "the primary outcome").replace("_", " ")} after the reports settle.')
        frame = next((asset for asset in card if 'segment_report_id' in asset), None)
        if frame:
            element = 'original video opening'
            reference = (f'{frame["asset"]}, {frame["timestamp_ms"]}–{frame["segment_end_ms"]} ms '
                         f'({frame["segment_report_id"]})')
            times = ', '.join(str(a['timestamp_ms']) for a in card if 'timestamp_ms' in a)
            change = (f'For {region}, compare a new opening with the control frames at {times} ms. '
                      f'Keep offer and CTA fixed; judge the edit using {request["success_event"].replace("_", " ")}.')
        source_id = frame['segment_report_id'] if frame else ad_id
        source = 'template_fallback'
        if client and client.config.vision_model and card:
            try:
                readings = read_frames(root, client, request, card)
                for reading, chosen in readings:
                    time = f' at {chosen["timestamp_ms"]} ms' if 'timestamp_ms' in chosen else ''
                    snippet = reading.on_screen_text.strip()
                    selected.append({'ad_variant_id':ad_id,'element':'model-inspected creative',
                                     'source_id':chosen.get('segment_report_id',ad_id),
                                     'reason':f'Requested creative comparison grounded in the inspected frame; validate using {request.get("success_event","the primary outcome")}.',
                                     'reference':f'{chosen["asset"]}{time}',
                                     'proposed_change':f'{reading.proposed_change} Frame text for manual review: {snippet or "(none reported)"}.'})
                    if sources is not None:
                        sources.append('model')
                if readings:
                    ledger.cite(ad_id,'Catalog creative used as the control reference')
                    continue
            except BudgetPause:
                raise
            except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
                card.append({'vision_status': 'fallback', 'error_type': type(error).__name__})
        if reference:
            selected.append({'ad_variant_id': ad_id, 'element': element,
                             'source_id': source_id,
                             'reason': f'Requested creative comparison grounded in {element}; validate using {request.get("success_event", "the primary outcome")}.',
                             'reference': reference, 'proposed_change': change})
            if sources is not None:
                sources.append(source)
            ledger.cite(ad_id, 'Catalog creative used as the control reference')
    return selected, media
