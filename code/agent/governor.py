"""Persistent per-model quotas. Missing account limits block live requests."""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import math
from pathlib import Path
import re
import time


class BudgetPause(RuntimeError):
    """The caller should checkpoint and resume after operator or quota reset."""


def reset_seconds(text):
    if not text:
        return None
    tokens = re.findall(r'(\d+(?:\.\d+)?)(ms|s|m|h)', text)
    if not tokens or ''.join(a + b for a, b in tokens) != text:
        return None
    return sum(float(n) * {'ms': .001, 's': 1, 'm': 60, 'h': 3600}[unit] for n, unit in tokens)


class TokenGovernor:
    def __init__(self, path, limits):
        self.path = Path(path)
        self.limits = limits
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def state(self):
        with self.path.with_suffix('.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = json.loads(self.path.read_text()) if self.path.exists() else {}
            try:
                yield data
            finally:
                temporary = self.path.with_suffix('.tmp')
                temporary.write_text(json.dumps(data, indent=2) + '\n')
                temporary.replace(self.path)

    def reserve(self, model, payload):
        limit = self.limits.get(model, {})
        local = limit.get('budget_basis') == 'local_cap_provider_daily_unknown'
        required = ('daily_tokens','daily_requests','tokens_per_minute','requests_per_minute')
        if any(limit.get(k) is None for k in required):
            raise BudgetPause('Account limits missing for selected model')
        if any(type(limit[k]) is not int or limit[k] < 0 for k in required):
            raise BudgetPause('Account limits must be nonnegative integer allowances')
        now = time.time()
        if local:
            window = limit.get('budget_id')
            if not isinstance(window,str) or not window:
                raise BudgetPause('Local budget approval ID missing')
        else:
            if limit.get('reset_at') is None:
                raise BudgetPause('Account limits missing for selected model')
            window = limit['reset_at']
            reset = datetime.fromisoformat(window).timestamp()
            if now >= reset:
                raise BudgetPause('Daily quota window expired; confirm next reset and remaining allowance')
        # Upper-bound text planning via UTF-8 bytes, plus fixed image allowance.
        serialized = json.dumps(payload, ensure_ascii=False)
        image_count = serialized.count('"type": "image_url"')
        payload_copy = dict(payload)
        if image_count:
            payload_copy['messages'] = [
                dict(m, content=[c for c in m['content'] if c.get('type') != 'image_url'])
                if isinstance(m['content'], list) else m for m in payload['messages']
            ]
        estimate = len(json.dumps(payload_copy, ensure_ascii=False).encode()) + image_count * 4096 + payload['max_completion_tokens']
        with self.state() as state:
            entry = state.setdefault(model, {'window': window, 'budget_basis':limit.get('budget_basis','operator_supplied_allowance'), 'reserved_tokens': 0,
                                              'reserved_requests': 0, 'minute': [], 'headers': {}})
            if entry['window'] != window:
                if local or entry.get('budget_basis') == 'local_cap_provider_daily_unknown':
                    raise BudgetPause('Cannot replace an approved local budget with a new allowance')
                if datetime.fromisoformat(entry['window']).timestamp() > now:
                    raise BudgetPause('Cannot change the active daily window')
                entry.update(window=window, reserved_tokens=0, reserved_requests=0, minute=[], headers={})
            remaining_tokens = limit['daily_tokens'] - entry['reserved_tokens']
            remaining_requests = limit['daily_requests'] - entry['reserved_requests']
            if estimate > remaining_tokens or remaining_requests <= 0:
                raise BudgetPause('Local token/request budget exhausted before next request' if local else 'Daily budget exhausted before next request')
            if estimate > limit['tokens_per_minute']:
                raise BudgetPause('Request estimate exceeds per-minute token allowance')
            entry['minute'] = [x for x in entry['minute'] if x[0] > now - 60]
            used = sum(x[1] for x in entry['minute'])
            wait = max(0, entry['minute'][0][0] + 60 - now) if entry['minute'] and (
                used + estimate > limit['tokens_per_minute'] or len(entry['minute']) >= limit['requests_per_minute']
            ) else 0
            for kind, need in (('tokens', estimate), ('requests', 1)):
                observed = entry['headers'].get(kind)
                if observed and observed['remaining'] < need and observed['reset'] > now:
                    wait = max(wait, observed['reset'] - now)
            if wait:
                return math.ceil(wait)
            entry['reserved_tokens'] += estimate
            entry['reserved_requests'] += 1
            entry['minute'].append([now, estimate])
        return 0

    def observe(self, model, headers):
        """Persist only allowlisted quota headers, never credentials."""
        if not headers:
            return
        normalized = {k.lower(): v for k, v in headers.items()}
        with self.state() as state:
            entry = state.get(model)
            if entry is None:
                return
            for kind in ('tokens', 'requests'):
                remaining = normalized.get('x-ratelimit-remaining-' + kind)
                reset = reset_seconds(normalized.get('x-ratelimit-reset-' + kind))
                if remaining and remaining.isdigit() and reset is not None:
                    entry['headers'][kind] = {'remaining': int(remaining), 'reset': time.time() + reset}
