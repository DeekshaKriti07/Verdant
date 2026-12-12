"""Refresh bounded gate evidence without asserting final acceptance."""
import json
from pathlib import Path
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[2]


def command(script, *args):
    argv = [sys.executable, script, *args]
    result = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True)
    output = result.stdout.strip()
    print(f'{script}: exit {result.returncode}')
    print(output)
    payload = next((line for line in reversed(output.splitlines()) if line.startswith('{')), '{}')
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        data = {}
    return result.returncode, data, output


def main():
    path = ROOT / 'code/evaluation/acceptance.yaml'
    data = yaml.safe_load(path.read_text())
    gates = data['gates']
    audit_exit, audit, _ = command('code/evaluation/accept.py', '--stage', 'S1')
    injection_exit, injection, _ = command('code/evaluation/selftest.py')
    preflight_exit, _, _ = command('code/tools/preflight.py')
    preflight = json.loads((ROOT / 'code/evaluation/preflight.json').read_text())
    fixture_exit, _, output = command('judging_fixtures.py', '.')
    evidence = f'python3 code/evaluation/accept.py --stage S1: exit {audit_exit}; {audit}'
    if audit.get('cases') == 500 and audit.get('FAIL') == 0:
        gates['A1'] = {'status': 'tested', 'check': evidence}
        gates['A2'] = {'status': 'partial', 'check': evidence + '; 500-row order checked at runtime'}
    else:
        gates['A1'] = {'status': 'failed', 'check': evidence}
    selftest_status = ('tested' if injection_exit == 0 and injection.get('all_caught') is True
                       and not injection.get('clean_errors') else 'failed')
    gates['A16'] = {'status': selftest_status,
                    'check': f'python3 code/evaluation/selftest.py: exit {injection_exit}; {injection}',
                    'limit': 'Coverage is limited to the injected fixture faults.'}
    gates['A19'] = {'status': 'blocked' if not preflight['submission_ready'] else 'tested',
                    'check': f'python3 code/tools/preflight.py: exit {preflight_exit}; submission_ready={preflight["submission_ready"]}'}
    data['fixtures'] = {'exit': fixture_exit, 'summary': output.splitlines()[-1] if output else 'no output'}
    data['stage_accepted'] = False
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return 0 if audit_exit == 2 and selftest_status == 'tested' and fixture_exit == 0 and not preflight['local_artifact_errors'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
