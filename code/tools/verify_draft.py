"""Extract an existing draft into a new directory and reproduce its output."""
import hashlib,json,subprocess,sys,uuid,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    pre=json.loads((ROOT/'code/evaluation/preflight.json').read_text());archive=Path(pre['draft_archive'])
    dest=ROOT.parent/('verdant-verification-'+uuid.uuid4().hex[:8]);(dest/'code').mkdir(parents=True)
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():
            if not (dest/'code'/n).resolve().is_relative_to(dest/'code'):raise ValueError('unsafe archive member')
        z.extractall(dest/'code')
    (dest/'dataset').symlink_to(ROOT/'dataset',target_is_directory=True)
    result=subprocess.run([sys.executable,str(dest/'code/main.py')],capture_output=True,text=True,timeout=120,cwd=dest)
    original=hashlib.sha256((ROOT/'output.csv').read_bytes()).hexdigest()
    extracted=hashlib.sha256((dest/'output.csv').read_bytes()).hexdigest() if (dest/'output.csv').exists() else None
    report={'archive':str(archive),'verification_directory':str(dest),'exit_code':result.returncode,'output_hash_original':original,'output_hash_extracted':extracted,'identical':original==extracted,'stdout':result.stdout,'stderr':result.stderr,'dependency_environment':'existing repository venv, not clean install','dataset':'read-only-use symlink to original inputs; no data copied into archive'}
    (ROOT/'code/docs/archive_reproduction.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k not in ('stdout','stderr')},indent=2))
    return 0 if result.returncode==0 and original==extracted else 1
if __name__=='__main__':raise SystemExit(main())
