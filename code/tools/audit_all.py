"""One-shot submission audit. Read-only against the repo: it runs the project's own tests and
evaluator, re-checks output.csv against the contract, compares the sample run with the worked
answers, measures request-intent coverage and output quality, and lists submission blockers.
Usage: python3 code/tools/audit_all.py [--skip-tests] [--no-sample-run]
Exit code 0 = no FAIL and no blockers; 1 = FAIL present; 2 = no FAIL but blockers remain.
Intent detection below is a coarse lexical audit heuristic. It never feeds the agent."""
import argparse, csv, json, re, shutil, subprocess, sys, tempfile, zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLS = ['case_id', 'allocations_json', 'unallocated_budget_usd', 'decision_metrics_json',
        'creative_recommendations_json', 'comparisons_json', 'evidence_refs_json', 'rationale']
JSON_COLS = [c for c in COLS if c.endswith('_json')]
R = []  # (area, name, status, detail)


def add(area, name, status, detail=''):
    R.append((area, name, status, str(detail)))


def rows(path):
    with open(path, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def keys(o, p=''):
    s = set()
    if isinstance(o, dict):
        for k, v in o.items():
            s.add(p + k); s |= keys(v, p + k + '.')
    elif isinstance(o, list):
        for v in o: s |= keys(v, p)
    return s


def grams(text, n=8):
    w = re.findall(r"[a-z0-9$%.']+", text.lower())
    return {' '.join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def run(cmd, cwd=ROOT, timeout=900):
    env = {'PYTHONPATH': str(ROOT / 'code'), 'PATH': '/usr/bin:/bin:/usr/local/bin', 'HOME': str(Path.home())}
    return subprocess.run(cmd, cwd=cwd, env={**__import__('os').environ, **env}, capture_output=True, text=True, timeout=timeout)


def check_files():
    need = ['AGENTS.md', 'code/main.py', 'code/README.md', 'code/requirements.txt', 'code/.env.example',
            'code/evaluation/evaluation.md', 'code/evaluation/usage_report.md', 'output.csv']
    for f in need:
        add('files', f, 'PASS' if (ROOT / f).is_file() else 'FAIL', '' if (ROOT / f).is_file() else 'missing')
    pr = list((ROOT / 'code/prompts').glob('*')) if (ROOT / 'code/prompts').is_dir() else []
    add('files', 'prompt files', 'PASS' if len(pr) >= 3 else 'WARN', f'{len(pr)} prompt file(s) under code/prompts (every prompt should be a versioned file)')
    log = ROOT / 'log.txt'
    if not log.is_file():
        add('files', 'log.txt', 'BLOCKER', 'missing; create/append per AGENTS.md')
    else:
        text = log.read_text(encoding='utf-8', errors='replace')
        blocks = re.split(r'^## ', text, flags=re.M)[1:]
        bad = 0
        for b in blocks:
            if 'SESSION START' in b.split('\n')[0]: continue
            pos = [b.find(x) for x in ('User Prompt:', 'Agent Response Summary:', 'Actions:', 'Context:')]
            if min(pos) < 0 or pos != sorted(pos): bad += 1
        ok = blocks and 'SESSION START' in blocks[0].split('\n')[0] and bad == 0
        add('files', 'log.txt format', 'PASS' if ok else 'FAIL', f'{len(blocks)} entries, {bad} malformed')
        add('files', 'log.txt CRLF', 'FAIL' if b'\r\n' in log.read_bytes() else 'PASS')
    tr = ROOT / 'agent-trace'
    add('files', 'agent-trace export', 'PASS' if tr.is_dir() and any(tr.rglob('*')) else 'BLOCKER',
        'present' if tr.is_dir() else 'missing; follow agent_trace_instructions.md, record gaps in log.txt')
    ign = (ROOT / '.gitignore').read_text() if (ROOT / '.gitignore').is_file() else ''
    add('hygiene', '.env ignored', 'PASS' if re.search(r'^\.env$', ign, re.M) else 'FAIL')
    secret = re.compile(r'(?:gsk_|xai-|sk-)[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')
    hits = []
    for p in ROOT.rglob('*'):
        if not p.is_file() or '.git' in p.parts or p.suffix in ('.jpg', '.mp4', '.png', '.zip', '.pyc', '.sqlite', '.csv') or p.name == '.env': continue
        if 'dataset' in p.parts or '.venv' in p.parts: continue
        try:
            if secret.search(p.read_text(errors='ignore')): hits.append(str(p.relative_to(ROOT)))
        except OSError: pass
    add('hygiene', 'secret scan', 'FAIL' if hits else 'PASS', hits[:5])
    env = ROOT / '.env'
    if env.is_file():
        tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', '.env'], cwd=ROOT, capture_output=True).returncode == 0
        add('hygiene', '.env not tracked', 'FAIL' if tracked else 'PASS')


def check_tests(skip):
    if skip:
        add('tests', 'pytest', 'SKIP', '--skip-tests'); return
    r = run([sys.executable, '-m', 'pytest', 'code/tests', '-q'])
    tail = (r.stdout.strip().splitlines() or [''])[-1]
    add('tests', 'pytest', 'PASS' if r.returncode == 0 else 'FAIL', tail)
    st = ROOT / 'code/evaluation/selftest.py'
    if st.is_file():
        r = run([sys.executable, str(st)])
        out = r.stdout + r.stderr
        m = re.findall(r'(\d+)\s*(?:/|of)\s*(\d+)', out)
        add('tests', 'evaluator self-test', 'PASS' if r.returncode == 0 else 'FAIL', (m[-1][0] + '/' + m[-1][1]) if m else out.strip()[-120:])
    for f in ('judging_fixtures.py',):
        if (ROOT / f).is_file():
            r = run([sys.executable, f, '.'])
            fails = [l for l in r.stdout.splitlines() if l.startswith('FAIL')]
            skips = [l for l in r.stdout.splitlines() if l.startswith('SKIP')]
            add('tests', f, 'FAIL' if fails else ('WARN' if skips else 'PASS'), f'{len(fails)} fail, {len(skips)} skipped (live checks)' )


def check_output():
    out_p = ROOT / 'output.csv'
    if not out_p.is_file(): return None, None
    raw = out_p.read_bytes()
    out = rows(out_p); req = rows(ROOT / 'dataset/marketing_requests.csv')
    with open(out_p, newline='', encoding='utf-8') as f: header = next(csv.reader(f))
    add('output', 'header/column order', 'PASS' if header == COLS else 'FAIL')
    add('output', 'row count', 'PASS' if len(out) == len(req) == 500 else 'FAIL', f'{len(out)} rows')
    add('output', 'unique ids', 'PASS' if len({r['case_id'] for r in out}) == len(out) else 'FAIL')
    add('output', 'input order preserved', 'PASS' if [r['case_id'] for r in out] == [r['case_id'] for r in req] else 'FAIL')
    add('output', 'LF / no BOM', 'PASS' if b'\r\n' not in raw and raw[:3] != b'\xef\xbb\xbf' else 'FAIL')
    bad = 0
    for r in out:
        for c in JSON_COLS:
            try:
                v = json.loads(r[c]); assert isinstance(v, list) and all(isinstance(x, dict) for x in v)
                assert '\n' not in r[c] and r[c] == json.dumps(v, separators=(',', ':'), ensure_ascii=False)
            except Exception: bad += 1
    add('output', 'compact JSON arrays of objects', 'PASS' if not bad else 'FAIL', f'{bad} bad cells')
    bud = {r['case_id']: float(r['budget_usd']) for r in req}; viol = 0
    for r in out:
        a = sum(x['allocation_usd'] for x in json.loads(r['allocations_json']))
        if abs(bud[r['case_id']] - a - float(r['unallocated_budget_usd'])) > .011: viol += 1
    add('output', 'budget conservation', 'PASS' if not viol else 'FAIL', f'{viol} violations')
    z = [r['case_id'] for r in out if any(m['primary'].get('value') == 0 and m['primary'].get('status') != 'confirmed' for m in json.loads(r['decision_metrics_json']))]
    add('output', 'zero only when confirmed', 'PASS' if not z else 'FAIL', z[:5])
    samp = rows(ROOT / 'dataset/sample_output.csv')
    for c in ['allocations_json', 'decision_metrics_json', 'creative_recommendations_json', 'comparisons_json', 'evidence_refs_json']:
        so, sa = set(), set()
        for r in out: so |= keys(json.loads(r[c]))
        for r in samp: sa |= keys(json.loads(r[c]))
        miss = sorted(sa - so)
        add('schema', c + ' keys vs worked answers', 'PASS' if not miss else 'WARN', f'missing {miss}' if miss else f'extra {sorted(so - sa)[:6]}')
    return out, req


def sample_parity(skip):
    if skip:
        add('samples', 'sample parity', 'SKIP', '--no-sample-run'); return
    tmp = Path(tempfile.mkdtemp()); dst = tmp / 'repo'
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns('.git', 'runs', '__pycache__', '.venv', '.pytest_cache', '*.zip'))
    (dst / 'code/runs').mkdir(exist_ok=True)
    r = run([sys.executable, 'code/main.py', '--requests', 'dataset/sample_marketing_requests.csv', '--output', 'sample_out.csv', '--no-evaluate'], cwd=dst)
    p = dst / 'sample_out.csv'
    if r.returncode != 0 or not p.is_file():
        add('samples', 'sample run', 'FAIL', (r.stderr or r.stdout)[-200:]); return
    ours = {x['case_id']: x for x in rows(p)}; ref = {x['case_id']: x for x in rows(ROOT / 'dataset/sample_output.csv')}
    ok_alloc = 0; fm = fc = 0; rec = []; cmp_ok = 0; cmp_tot = 0; cr_ref = cr_both = cr_extra = 0
    for c, s in ref.items():
        o = ours[c]
        A = lambda x: sorted((a['ad_variant_id'], a['scope']['scope_id'], round(a['allocation_usd'])) for a in json.loads(x['allocations_json']))
        ok_alloc += A(s) == A(o)
        def flat(x):
            d = {}
            for m in json.loads(x['decision_metrics_json']):
                k = (m['ad_variant_id'], m['scope']['scope_id'])
                for part in ('primary', 'secondary'):
                    for f, v in m[part].items(): d[(k, part, f)] = v
            return d
        a, b = flat(s), flat(o)
        for k in a:
            fc += 1; fm += (k in b and (b[k] == a[k] or (isinstance(a[k], (int, float)) and isinstance(b.get(k), (int, float)) and abs(a[k] - b[k]) <= .011)))
        sr = {e['source_id'] for e in json.loads(s['evidence_refs_json'])}; orr = {e['source_id'] for e in json.loads(o['evidence_refs_json'])}
        rec.append(len(sr & orr) / len(sr) if sr else 1.0)
        sc = sorted(x['status'] for x in json.loads(s['comparisons_json'])); oc = sorted(x['status'] for x in json.loads(o['comparisons_json']))
        if sc: cmp_tot += 1; cmp_ok += sc == oc
        s_has = bool(json.loads(s['creative_recommendations_json'])); o_has = bool(json.loads(o['creative_recommendations_json']))
        cr_ref += s_has; cr_both += s_has and o_has; cr_extra += o_has and not s_has
    n = len(ref)
    add('samples', 'allocations vs worked answers', 'PASS' if ok_alloc == n else 'FAIL', f'{ok_alloc}/{n}')
    add('samples', 'decision-metric fields', 'PASS' if fm == fc else 'FAIL', f'{fm}/{fc}')
    add('samples', 'evidence-ref recall (mean)', 'PASS' if sum(rec) / n >= .9 else 'WARN', f'{sum(rec) / n:.2f}')
    add('samples', 'comparison statuses (cases with reference comparisons)', 'PASS' if cmp_ok == cmp_tot else 'FAIL', f'{cmp_ok}/{cmp_tot} match')
    add('samples', 'creative presence', 'PASS' if cr_extra <= 3 else 'WARN', f'reference has creative in {cr_ref}; we match {cr_both}; we add creative where reference has none in {cr_extra}')
    shutil.rmtree(tmp, ignore_errors=True)


def coverage(out, req):
    if not out: return
    q = {r['case_id']: r['question'].lower() for r in req}
    test = lambda t: bool(re.search(r'\b(test|experiment|a/b|controlled|trial)\b', t) and re.search(r'\b(propose|draft|design|run|write|specify|plan|set up|reserve|worth)\b', t))
    price = lambda t: bool(re.search(r'\$\s?\d[\d,.]*\s*(?:of media\s*)?(?:for each arm|per arm|each arm)|per[- ]arm|fee', t))
    dead = lambda t: bool(re.search(r'deadline|results? (?:by|before)|before [a-z]+ \d', t))
    miss_t = []; miss_p = []; miss_d = []; asks_t = 0
    for r in out:
        t = q[r['case_id']]; cmps = json.loads(r['comparisons_json'])
        proposed = [c for c in cmps if c['status'] == 'proposed']
        if test(t):
            asks_t += 1
            if not proposed: miss_t.append(r['case_id'])
        if price(t) and proposed and not all('estimated_cost_usd' in c for c in proposed): miss_p.append(r['case_id'])
        if dead(t) and proposed and not all('fits_deadline' in c for c in proposed): miss_d.append(r['case_id'])
    add('coverage', 'test-asking requests with a proposed comparison', 'PASS' if not miss_t else 'WARN', f'{asks_t - len(miss_t)}/{asks_t} (heuristic); missing e.g. {miss_t[:6]}')
    add('coverage', 'priced tests carry cost fields', 'PASS' if not miss_p else 'WARN', f'{len(miss_p)} candidates e.g. {miss_p[:5]}')
    add('coverage', 'deadline tests carry fits_deadline', 'PASS' if not miss_d else 'WARN', f'{len(miss_d)} candidates e.g. {miss_d[:5]}')


def quality(out, req):
    if not out: return
    q = {r['case_id']: r['question'] for r in req}
    texts = Counter(); copied = []; generic = Counter()
    for r in out:
        qg = grams(q[r['case_id']])
        for c in json.loads(r['creative_recommendations_json']):
            texts[c['proposed_change'][:100]] += 1
            if qg & grams(c['proposed_change']): copied.append(r['case_id'])
        for c in json.loads(r['comparisons_json']):
            blob = ' '.join(map(str, c.get('arms', []))) + ' ' + json.dumps(c.get('treatment_overrides', ''))
            if c['status'] == 'proposed' and qg & grams(blob): copied.append(r['case_id'])
            generic[re.sub(r'ad_\d+', 'AD', ' '.join(map(str, c.get('arms', []))))[:80]] += 1
    n = sum(texts.values()); top = texts.most_common(1)[0] if texts else ('', 0)
    add('quality', 'creative text repetition', 'PASS' if not n or top[1] / n < .15 else 'FAIL', f'{len(texts)} distinct in {n}; top share {top[1] / n:.0%}' if n else 'none')
    add('quality', 'treatment/creative copies the question (8-word overlap)', 'PASS' if not copied else 'WARN', f'{len(set(copied))} cases e.g. {sorted(set(copied))[:6]}')
    gen = [k for k, v in generic.items() if re.search(r'requested product, eligibility|action cue', k.lower())]
    add('quality', 'generic placeholder treatments', 'PASS' if not gen else 'FAIL', gen[:2])
    nr = sum('needs_review=true' in r['rationale'] for r in out)
    add('quality', 'needs_review is informative', 'PASS' if nr < len(out) * .6 else 'WARN', f'{nr}/{len(out)} rows flagged' + (' (a flag on nearly every row carries no signal)' if nr >= len(out) * .6 else ''))
    ev = {r['case_id']: len(json.loads(r['evidence_refs_json'])) for r in out}
    add('quality', 'every row cites evidence', 'PASS' if min(ev.values()) > 0 else 'FAIL', f'min {min(ev.values())} refs')


def check_reports():
    u = ROOT / 'code/evaluation/usage_report.md'
    if u.is_file():
        calls = re.search(r'Total calls:\s*(\d+)', u.read_text())
        n = int(calls.group(1)) if calls else 0
        add('reports', 'model calls in usage report', 'PASS' if n > 0 else 'BLOCKER', f'{n} calls; the spec requires the full-run token/cost report, and the model path should be exercised')
    e = ROOT / 'code/evaluation/evaluation.md'
    if e.is_file():
        t = e.read_text(); w = len(re.findall(r'— WARN', t)); p = len(re.findall(r'— PASS', t)); f = len(re.findall(r'— FAIL', t))
        add('reports', 'evaluation verdicts', 'WARN' if p == 0 else 'PASS', f'{p} PASS / {w} WARN / {f} FAIL (all WARN means the judge step has not run)')
    pf = ROOT / 'code/evaluation/preflight.json'
    if pf.is_file():
        j = json.loads(pf.read_text())
        add('reports', 'project preflight', 'FAIL' if j.get('local_artifact_errors') else 'PASS', j.get('local_artifact_errors') or 'no local artifact errors')
    for z in ('code.zip', 'chat_transcript.zip', 'agent-trace.zip'):
        add('packaging', z, 'PASS' if (ROOT / z).is_file() else 'BLOCKER', 'present' if (ROOT / z).is_file() else 'not built yet (python3 code/tools/package_submission.py)')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--skip-tests', action='store_true'); ap.add_argument('--no-sample-run', action='store_true')
    a = ap.parse_args()
    check_files(); out, req = check_output(); check_tests(a.skip_tests); sample_parity(a.no_sample_run)
    coverage(out, req); quality(out, req); check_reports()
    cnt = Counter(s for _, _, s, _ in R)
    lines = ['# Submission audit', '', '| Area | Check | Status | Detail |', '|---|---|---|---|']
    icon = {'PASS': 'PASS', 'FAIL': '**FAIL**', 'WARN': 'WARN', 'BLOCKER': '**BLOCKER**', 'SKIP': 'SKIP'}
    for ar, nm, st, d in R: lines.append(f'| {ar} | {nm} | {icon[st]} | {d.replace("|", "/")} |')
    verdict = 'NOT READY' if cnt['FAIL'] or cnt['BLOCKER'] else ('READY (review WARNs)' if cnt['WARN'] else 'READY')
    lines += ['', f"**Totals:** {cnt['PASS']} pass, {cnt['WARN']} warn, {cnt['FAIL']} fail, {cnt['BLOCKER']} blockers, {cnt['SKIP']} skipped", f'**Verdict: {verdict}**',
              '', 'A passing audit is necessary, not sufficient: the operator still reads sample rows, runs the live pass, and signs off.']
    (ROOT / 'code/evaluation/audit_report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines)); return 1 if cnt['FAIL'] else (2 if cnt['BLOCKER'] else 0)


if __name__ == '__main__':
    raise SystemExit(main())