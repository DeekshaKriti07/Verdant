"""Verify campaign media locally and inspect selected original-video frames."""
import hashlib
import io
import shutil
import subprocess
from functools import lru_cache

from PIL import Image


@lru_cache(maxsize=128)
def decode_frame(path, timestamp_ms):
    ffmpeg = shutil.which('ffmpeg')
    if ffmpeg is None:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    return subprocess.run(
        [ffmpeg, '-nostdin', '-loglevel', 'error', '-ss', str(timestamp_ms / 1000),
         '-i', str(path), '-frames:v', '1', '-threads', '1', '-f', 'image2pipe',
         '-vcodec', 'png', 'pipe:1'],
        check=True, capture_output=True, timeout=15,
    ).stdout


@lru_cache(maxsize=256)
def inspect_asset(path, timestamp_ms=None):
    try:
        payload = path.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        if timestamp_ms is None:
            with Image.open(io.BytesIO(payload)) as image:
                image.load()
                return {'sha256': digest, 'format': image.format, 'size': list(image.size)}
        frame = decode_frame(path, timestamp_ms)
        with Image.open(io.BytesIO(frame)) as image:
            image.load()
            return {
                'sha256': digest, 'frame_sha256': hashlib.sha256(frame).hexdigest(),
                'timestamp_ms': timestamp_ms, 'size': list(image.size),
            }
    except (ImportError, OSError, subprocess.SubprocessError, ValueError):
        return None


def inspect_media(root, ad, deliveries, segments, ledger):
    media_root = (root / 'dataset/media').resolve()
    observations = []
    for position, raw_path in enumerate(ad['media_path'].splitlines(), 1):
        path = (root / 'dataset' / raw_path.strip()).resolve()
        if not path.is_relative_to(media_root):
            continue
        samples = [(None, None)]
        if path.suffix.lower() in {'.mp4', '.webm', '.mov'}:
            candidates = sorted((s for s in segments if s['delivery_id'] in deliveries),
                                key=lambda s: (s['segment_start_ms'], s['segment_report_id']))
            boundaries = {}
            for segment in candidates:
                boundaries.setdefault(segment['segment_start_ms'], segment)
            samples = list(boundaries.items())[:2] or [(0, None)]
        for timestamp, segment in samples:
            evidence = inspect_asset(path, timestamp)
            if not evidence:
                continue
            observations.append({'asset': raw_path, 'carousel_position': position, **evidence})
            if segment:
                source = segment['segment_report_id']
                ledger.cite(source, f'Original-video window {segment["segment_start_ms"]}–{segment["segment_end_ms"]} ms; decoded frame at window start')
                observations[-1]['segment_report_id'] = source
                observations[-1]['segment_end_ms'] = segment['segment_end_ms']
    return observations
