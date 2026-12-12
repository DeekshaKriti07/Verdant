"""Fetch Groq model metadata without issuing any inference request."""
import asyncio
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.llm import GROQ_BASE_URL, CallConfig, ModelClient


def main():
    config = CallConfig(provider='groq', base_url=GROQ_BASE_URL, bulk_model='', strong_model='')
    client = ModelClient(config, Path('calls.jsonl'))
    try:
        response = asyncio.run(client.models())
    except HTTPError as error:
        print(f'GET /models failed: HTTP {error.code}', file=sys.stderr)
        return 1
    except (URLError, OSError, ValueError, RuntimeError) as error:
        reason = 'GROQ_API_KEY missing; no request sent' if str(error) == 'API key unavailable' else type(error).__name__
        print(f'GET /models failed: {reason}', file=sys.stderr)
        return 1
    model_ids = sorted({row['id'] for row in response['data'] if row.get('active', True)})
    print('Active model IDs from GET /models:')
    print('\n'.join(model_ids))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
