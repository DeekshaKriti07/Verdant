"""Extract one real original-video segment-boundary frame, without vision claims."""
import hashlib,json,sqlite3,subprocess
from pathlib import Path
import imageio_ffmpeg
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
def main():
    with sqlite3.connect(':memory:', uri=True) as db:
        for name in ('ads','delivery_report','video_segment_metrics'):
            db.execute(f'ATTACH DATABASE ? AS {name}',((ROOT/'dataset'/f'{name}.sqlite').as_uri()+'?mode=ro',))
        rows=db.execute('''SELECT a.media_path,v.segment_report_id,v.segment_start_ms,v.segment_end_ms
          FROM video_segment_metrics.video_segment_metrics v JOIN delivery_report.delivery_report d USING(delivery_id)
          JOIN ads.ads a USING(ad_id) WHERE a.media_path LIKE '%.mp4' AND v.segment_start_ms>0
          ORDER BY v.segment_start_ms,v.segment_report_id''').fetchall()
    path,sid,start,end=rows[0];source=(ROOT/'dataset'/path).resolve()
    if not source.is_file():source=(ROOT/path).resolve()
    if not source.is_relative_to(ROOT/'dataset/media'):raise ValueError('media path escapes asset directory')
    digest=hashlib.sha256(source.read_bytes()).hexdigest();dest=ROOT/'code/evaluation/media';dest.mkdir(exist_ok=True)
    output=dest/f'{digest[:16]}-{start}ms.jpg'
    command=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-hide_banner','-loglevel','error','-y','-ss',str(start/1000),'-i',str(source),'-frames:v','1','-threads','1',str(output)]
    subprocess.run(command,check=True,timeout=45)
    with Image.open(output) as image:size=image.size
    report={'source_path':str(source.relative_to(ROOT)),'segment_report_id':sid,'timestamp_ms':start,'segment_end_ms':end,'asset_sha256':digest,'frame':str(output.relative_to(ROOT)),'dimensions':size,'command':command,'human_visual_verification':'pending','model_interpretation':'not performed'}
    (dest/'spotcheck.json').write_text(json.dumps(report,indent=2)+'\n')
    (ROOT/'code/evaluation/media_spotcheck.md').write_text('# Video extraction smoke test\n\n```json\n'+json.dumps(report,indent=2)+'\n```\n\nFrame timestamp is from original video start. Human verification pending; no visual content claim made. This is one frame, not full media coverage.\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
