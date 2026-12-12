# Video extraction smoke test

```json
{
  "source_path": "dataset/media/jbl/soundgear-sisters-training-1022795287549995.mp4",
  "segment_report_id": "video-segment_555",
  "timestamp_ms": 400,
  "segment_end_ms": 1679,
  "asset_sha256": "091501a2a5173d7235facd65a23b7415700d96cecfc9ac07d485c5f61906bca5",
  "frame": "code/evaluation/media/091501a2a5173d72-400ms.jpg",
  "dimensions": [
    360,
    640
  ],
  "command": [
    "/home/user/Verdant/.venv/lib/python3.13/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v7.0.2",
    "-nostdin",
    "-hide_banner",
    "-loglevel",
    "error",
    "-y",
    "-ss",
    "0.4",
    "-i",
    "/home/user/Verdant/dataset/media/jbl/soundgear-sisters-training-1022795287549995.mp4",
    "-frames:v",
    "1",
    "-threads",
    "1",
    "/home/user/Verdant/code/evaluation/media/091501a2a5173d72-400ms.jpg"
  ],
  "human_visual_verification": "pending",
  "model_interpretation": "not performed"
}
```

Frame timestamp is from original video start. Human verification pending; no visual content claim made. This is one frame, not full media coverage.
