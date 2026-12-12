"""Retrieve campaign briefs by their declared campaign identity."""
from functools import lru_cache
import re


@lru_cache(maxsize=16)
def read_briefs(directory):
    briefs = {}
    for path in sorted(directory.glob('*.md')):
        content = path.read_text(encoding='utf-8')
        match = re.search(r'\*\*Campaign ID\*\*\s+`([^`]+)`', content)
        if match:
            campaign = match[1]
            if campaign in briefs:
                raise ValueError(f'Duplicate brief for {campaign}')
            briefs[campaign] = (path.name, content)
    return briefs
