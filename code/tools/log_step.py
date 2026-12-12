"""Append an auditable substep without credentials or hidden reasoning."""
import argparse
from datetime import datetime, timezone
from pathlib import Path

def record(role, summary, actions, context='', prompt='Continuation of the current operator directive; see preceding user-turn entry.'):
    root = Path(__file__).resolve().parents[2]
    stamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with (root/'log.txt').open('a', encoding='utf-8', newline='\n') as f:
        f.write(f'\n## [{stamp}] {role}\n\nUser Prompt:\n{prompt}\n\nAgent Response Summary:\n{summary}\n\nActions:\n{actions}\n\nContext:\ntool=Arena.ai Agent Mode\n{context}\n')

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('role');p.add_argument('summary');p.add_argument('actions');p.add_argument('--context',default='');p.add_argument('--prompt',default='Continuation of current operator directive.')
    a=p.parse_args();record(a.role,a.summary,a.actions,a.context,a.prompt)
