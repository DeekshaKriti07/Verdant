"""Explicitly approved single-request quota probe; never runs the pipeline."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'code'))
from agent.llm import GROQ_BASE_URL, read_api_key

HEADERS = {'retry-after', 'x-ratelimit-limit-requests', 'x-ratelimit-remaining-requests',
           'x-ratelimit-reset-requests', 'x-ratelimit-limit-tokens',
           'x-ratelimit-remaining-tokens', 'x-ratelimit-reset-tokens'}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def safe_headers(headers, key):
    return {name.lower(): str(value).replace(key, '[REDACTED]')[:256]
            for name, value in headers.items() if name.lower() in HEADERS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approve-one-probe', action='store_true')
    args = parser.parse_args()
    settings = yaml.safe_load((ROOT / 'code/config/models.yaml').read_text())
    if settings.get('provider') != 'groq' or settings.get('base_url', '').rstrip('/') != GROQ_BASE_URL or settings.get('billing_tier') != 'free':
        parser.error('Probe requires the configured Groq Free tier endpoint')
    estimate = {'stage': 'quota_probe_only', 'model': settings['bulk_model'],
                'http_attempts_max': 1, 'estimated_input_tokens': 100,
                'max_completion_tokens': 64, 'estimated_billed_usd_on_free_tier': 0,
                'automatic_retries': 0, 'submission_evidence': False}
    if not args.approve_one_probe:
        print(json.dumps({**estimate, 'live_requests_made': 0}, indent=2))
        return 0
    key = read_api_key('GROQ_API_KEY', ROOT / '.env')
    if not key:
        parser.error('Groq key unavailable; no request sent')
    prompt = (ROOT / 'code/prompts/quota_probe.v1.txt').read_text().strip()
    if len(prompt.encode()) > 100:
        parser.error('Probe prompt exceeds the approved small-request scope')
    report = ROOT / 'code/runs/quota-probe-approval-v1.json'
    report.parent.mkdir(parents=True, exist_ok=True)
    record = {**estimate, 'started_at': datetime.now(timezone.utc).isoformat(),
              'status': 'reserved', 'http_status': None, 'usage': None,
              'daily_token_remaining': None, 'daily_token_reset_at': None,
              'quota_headers': {}, 'note': 'Request headers report daily requests and per-minute tokens, not remaining daily tokens.'}
    try:
        with report.open('x') as stream:
            stream.write(json.dumps(record, indent=2)+'\n')
    except FileExistsError:
        previous = json.loads(report.read_text())
        print(json.dumps({'status': 'already_reserved_no_new_request', 'previous': previous}, indent=2))
        return 0
    payload = {'model': settings['bulk_model'], 'messages': [{'role': 'user', 'content': prompt}],
               'max_completion_tokens': 64}
    request = urllib.request.Request(GROQ_BASE_URL + '/chat/completions',
                                    data=json.dumps(payload).encode(),
                                    headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                                             'Accept': 'application/json', 'User-Agent': 'Verdant-QuotaProbe/1.0'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            record['http_status'] = response.status
            record['quota_headers'] = safe_headers(response.headers, key)
            result = json.load(response)
            usage = result.get('usage') or {}
            record['usage'] = {name: usage.get(name) if type(usage.get(name)) is int else None
                               for name in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
            reasoning = (usage.get('completion_tokens_details') or {}).get('reasoning_tokens')
            record['usage']['reasoning_tokens'] = reasoning if type(reasoning) is int else None
            record['status'] = 'completed'
    except urllib.error.HTTPError as error:
        record['http_status'] = error.code
        record['quota_headers'] = safe_headers(error.headers or {}, key)
        record['status'] = 'rate_limited_stopped' if error.code == 429 else 'http_error_stopped'
        error.close()
    except Exception as error:
        record['status'] = 'failed_stopped'
        record['error_type'] = type(error).__name__
    record['finished_at'] = datetime.now(timezone.utc).isoformat()
    temporary = report.with_suffix('.tmp')
    temporary.write_text(json.dumps(record, indent=2)+'\n')
    temporary.replace(report)
    print(json.dumps(record, indent=2))
    return 0 if record['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
