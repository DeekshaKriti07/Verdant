"""Build the three submission archives and verify them. Never fabricates log.txt or traces and
never uploads. Refuses to build when required inputs are missing or unsafe.
Usage: python3 code/tools/package_submission.py [--allow-nonfinal]
Without --allow-nonfinal it also refuses when the last audit reported FAIL/BLOCKER lines."""
import argparse, hashlib, json, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(r'(?:gsk_|xai-|sk-)[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')
KEEP_DOCS = {'UNDERSTANDING.md', 'data_dictionary.md'}
SKIP_NAMES = {'.DS_Store', '.env'}
SKIP_DIRS = {'__pycache__', '.pytest_cache', '.venv', 'venv', 'node_modules', '.idea', '.git'}


def fail(msg):
    print('REFUSED:', msg); raise SystemExit(1)


def code_files(latest):
    for p in sorted((ROOT / 'code').rglob('*')):
        rel = p.relative_to(ROOT / 'code')
        if not p.is_file() or SKIP_DIRS & set(rel.parts) or p.name in SKIP_NAMES or p.suffix in ('.pyc', '.zip'):
            continue
        if rel.parts[0] == 'docs' and p.name not in KEEP_DOCS: continue
        if rel.parts[0] == 'runs' and not (p.name == 'latest.json' or p.is_relative_to(latest)): continue
        yield p, rel


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--allow-nonfinal', action='store_true'); a = ap.parse_args()
    log = ROOT / 'log.txt'
    if not log.is_file(): fail('log.txt is missing. Create it per AGENTS.md; this tool will not invent one.')
    if b'\r\n' in log.read_bytes(): fail('log.txt has CRLF line endings; it must be LF.')
    if SECRET.search(log.read_text(errors='ignore')): fail('possible secret in log.txt')
    out = ROOT / 'output.csv'
    if not out.is_file(): fail('output.csv missing; run python3 code/main.py first')
    run_meta = json.loads((ROOT / 'code/runs/latest.json').read_text()); latest = ROOT / run_meta['run_dir']
    manifest = json.loads((latest / 'manifest.json').read_text())
    if hashlib.sha256(out.read_bytes()).hexdigest() != manifest['output_sha256']:
        fail('output.csv does not match the latest run manifest; regenerate it by running the solution')
    if not a.allow_nonfinal:
        rep = ROOT / 'code/evaluation/audit_report.md'
        if not rep.is_file(): fail('run python3 code/tools/audit_all.py first')
        text = rep.read_text()
        if '**FAIL**' in text or '**BLOCKER**' in text.replace('| **BLOCKER** | present', ''):
            blockers = [l for l in text.splitlines() if '**FAIL**' in l or ('**BLOCKER**' in l)]
            fail('audit still reports FAIL/BLOCKER lines (use --allow-nonfinal only for a draft):\n  ' + '\n  '.join(blockers[:12]))
    trace = ROOT / 'agent-trace'
    if not trace.is_dir() or not any(trace.rglob('*')):
        fail('agent-trace/ is missing or empty. Export sessions per agent_trace_instructions.md and note any gaps in log.txt.')
    for p in trace.rglob('*'):
        if p.is_file() and (p.name in ('auth.json', '.env') or SECRET.search(p.read_text(errors='ignore')) if p.stat().st_size < 5_000_000 else False):
            fail(f'credential-like content in {p.relative_to(ROOT)}; remove it before packaging')

    # agent-trace.zip
    tz = ROOT / 'agent-trace.zip'
    if tz.exists(): tz.rename(ROOT / f'agent-trace.old-{tz.stat().st_mtime_ns}.zip')
    with zipfile.ZipFile(tz, 'x', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(trace.rglob('*')):
            if p.is_file(): z.write(p, p.relative_to(ROOT))
    # chat_transcript.zip: exactly log.txt and agent-trace.zip at the root
    ct = ROOT / 'chat_transcript.zip'
    if ct.exists(): ct.rename(ROOT / f'chat_transcript.old-{ct.stat().st_mtime_ns}.zip')
    with zipfile.ZipFile(ct, 'x', zipfile.ZIP_DEFLATED) as z:
        z.write(log, 'log.txt'); z.write(tz, 'agent-trace.zip')
    # code.zip: solution files directly at the archive root
    cz = ROOT / 'code.zip'
    if cz.exists(): cz.rename(ROOT / f'code.old-{cz.stat().st_mtime_ns}.zip')
    n = 0
    with zipfile.ZipFile(cz, 'x', zipfile.ZIP_DEFLATED) as z:
        for p, rel in code_files(latest):
            if p.suffix in ('.py', '.md', '.json', '.jsonl', '.yaml', '.yml', '.txt') and SECRET.search(p.read_text(errors='ignore')):
                cz.unlink(); fail(f'secret-like text in {rel}')
            z.write(p, rel); n += 1
    errs = []
    for arc, must in ((cz, ['main.py', 'requirements.txt', 'README.md', '.env.example', 'evaluation/evaluation.md', 'evaluation/usage_report.md']),
                      (ct, ['log.txt', 'agent-trace.zip'])):
        with zipfile.ZipFile(arc) as z:
            names = z.namelist()
            if z.testzip(): errs.append(f'{arc.name}: CRC failure')
            errs += [f'{arc.name}: missing {m}' for m in must if m not in names]
            if arc is ct and sorted(names) != ['agent-trace.zip', 'log.txt']: errs.append('chat_transcript.zip must hold exactly log.txt and agent-trace.zip')
            bad = [x for x in names if x.startswith(('dataset/', '.git/', '.venv/')) or (arc is cz and x.endswith('.zip')) or x.endswith('.env')]
            errs += [f'{arc.name}: forbidden member {b}' for b in bad]
    if errs: fail('; '.join(errs))
    # clean-room reproduction: extract code.zip beside the dataset and regenerate output.csv
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(ROOT / 'dataset', tmp / 'dataset')
    with zipfile.ZipFile(cz) as z: z.extractall(tmp / 'code')
    r = subprocess.run([sys.executable, 'code/main.py', '--output', 'repro.csv', '--no-evaluate'], cwd=tmp, capture_output=True, text=True, timeout=900)
    repro = tmp / 'repro.csv'
    same = repro.is_file() and repro.read_bytes() == out.read_bytes()
    shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({'code_zip_files': n, 'archives': [cz.name, ct.name, tz.name], 'clean_room_exit': r.returncode,
                      'clean_room_output_identical': same, 'note': 'Place the extracted code.zip contents in code/ beside dataset/ to run.'}, indent=2))
    if r.returncode != 0 or not same:
        print('WARNING: clean-room reproduction did not match; inspect before uploading.'); return 2
    print('Archives verified. Open each one and read the file list yourself before uploading.'); return 0


if __name__ == '__main__':
    raise SystemExit(main())
