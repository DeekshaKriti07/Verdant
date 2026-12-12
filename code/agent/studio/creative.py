"""Use catalog copy, local assets and recorded video windows to ground advice."""
from .assets import inspect_media


def creative(root, cap, allocations, ledger):
    ads = {ad['ad_id']: ad for ad in cap.rows('ads')}
    deliveries = cap.rows('delivery_report')
    segments = cap.rows('video_segment_metrics')
    selected = []
    media = {}
    media_work = (root / 'dataset/media').is_dir()
    for allocation in allocations:
        ad_id = allocation['ad_variant_id']
        if ad_id in media:
            continue
        ad = ads[ad_id]
        delivery_ids = {row['delivery_id'] for row in deliveries if row['ad_id'] == ad_id}
        media[ad_id] = inspect_media(root, ad, delivery_ids, segments, ledger) if media_work else []
        reference = ad['ad_copy'] or ad['cta']
        element = 'catalog copy' if ad['ad_copy'] else 'CTA label'
        change = 'Keep this wording in the control. Change only the opening message in a follow-up copy test.'
        frame = next((asset for asset in media[ad_id] if 'segment_report_id' in asset), None)
        if frame:
            element = 'original video opening'
            reference = (
                f'{frame["asset"]}, {frame["timestamp_ms"]}–{frame["segment_end_ms"]} ms '
                f'({frame["segment_report_id"]})'
            )
            change = 'Use the cited segment as the control window. Test a different opening with the offer, CTA and placement held fixed.'
        if not reference:
            continue
        selected.append({
            'ad_variant_id': ad_id, 'element': element,
            'reference': reference, 'proposed_change': change,
        })
        ledger.cite(ad_id, 'Catalog creative used as the control reference')
    return selected, media
