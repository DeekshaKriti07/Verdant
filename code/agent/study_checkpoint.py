"""Atomic task checkpoints for quota-limited evidence studies."""
from datetime import datetime, timezone
import hashlib
import fcntl
import json
import os
from pathlib import Path
import re


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()


class StudyCheckpoint:
    def __init__(self, run, identity, *, resume=False):
        self.run = Path(run)
        identity_hash = digest(identity)
        manifest = self.run / 'checkpoint_manifest.json'
        if resume:
            previous = json.loads(manifest.read_text())
            if previous.get('identity_sha256') != identity_hash:
                raise ValueError('Study inputs, dataset, code, prompts or model policy changed; resume refused')
        else:
            self.run.mkdir(parents=True,exist_ok=False)
            manifest.write_text(json.dumps({'version':1,'identity_sha256':identity_hash},indent=2)+'\n')
        self.tasks = self.run / 'completed'
        self.tasks.mkdir(exist_ok=True)
        (self.run/'calls.jsonl').touch(exist_ok=True)
        with (self.run/'sessions.jsonl').open('a') as stream:
            stream.write(json.dumps({'started_at':datetime.now(timezone.utc).isoformat(),'resumed':resume})+'\n')

    def task(self, stage, key, compute):
        if not re.fullmatch('[a-z_]+',stage):
            raise ValueError('Invalid checkpoint stage')
        directory = self.tasks/stage
        directory.mkdir(exist_ok=True)
        path = directory/(digest(key)+'.json')
        with path.with_suffix('.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return self._task(path,key,compute)

    @staticmethod
    def _task(path,key,compute):
        if path.exists():
            record = json.loads(path.read_text())
            if record.get('key') != key or record.get('value_sha256') != digest(record.get('value')):
                raise ValueError('Checkpoint content mismatch; refusing cached task')
            return record['value']
        value = compute()
        record = {'key':key,'value_sha256':digest(value),'value':value}
        temporary = path.with_suffix('.tmp')
        with temporary.open('w') as stream:
            stream.write(json.dumps(record,ensure_ascii=False,allow_nan=False)+'\n')
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
        return value

    def progress(self):
        return {p.name:len(list(p.glob('*.json'))) for p in sorted(self.tasks.iterdir()) if p.is_dir()}


def study_identity(root, requests, controls, model_policy):
    root = Path(root)
    files = []
    for base in (root/'dataset',root/'code/agent',root/'code/prompts'):
        for path in sorted(base.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc':
                files.append((str(path.relative_to(root)),hashlib.sha256(path.read_bytes()).hexdigest()))
    for path in (root/'judging_model_evidence.py',root/'judging_fixtures.py',root/'code/evaluation/accept.py',root/'code/tools/contract_study.py',root/'code/contribution_terms.py',root/'code/request_rules.py'):
        files.append((str(path.relative_to(root)),hashlib.sha256(path.read_bytes()).hexdigest()))
    return {'requests':requests,'controls':controls,'model_policy':model_policy,'files':files}
