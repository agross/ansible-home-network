"""Prepare the dedicated checkout before Hermes loads project instructions."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid


HOME = Path('/opt/data/profiles/reviewer')
WORKSPACE = HOME / 'workspace' / 'consistency'
ROOT = Path.cwd().parent
STATE = ROOT / 'state.json'
CHECKOUT = ROOT / 'repo'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=CHECKOUT, text=True).strip()


def repository():
    owner, name = ROOT.relative_to(WORKSPACE).parts
    if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', f'{owner}/{name}'):
        raise ValueError('Invalid audit repository')
    return f'{owner}/{name}'


def prepare():
    repo = repository()
    if Path.cwd() != CHECKOUT:
        raise RuntimeError('Missing audit workdir')
    if not (CHECKOUT / '.git').exists():
        if any(CHECKOUT.iterdir()):
            raise RuntimeError('Unexpected files in audit workdir')
        git('init', '--quiet')
    if git('status', '--porcelain', '--ignored'):
        raise RuntimeError('Audit checkout has local changes')
    subprocess.run(['/opt/github-app/bin/git-app', '--repo', repo, '--', 'fetch',
                    '--quiet', '--no-tags', f'https://github.com/{repo}.git', 'HEAD'],
                   cwd=CHECKOUT, env=dict(os.environ, HERMES_HOME=str(HOME)), check=True)
    git('checkout', '--quiet', '--detach', 'FETCH_HEAD')
    sha = git('rev-parse', 'HEAD')
    specs = sorted(p.parent.name for p in (CHECKOUT / 'openspec/specs').glob('*/spec.md'))
    if not specs:
        raise RuntimeError('Missing accepted OpenSpec specifications')
    previous = json.loads(STATE.read_text()) if STATE.exists() else {}
    capability = next((s for s in specs if s > previous.get('capability', '')), specs[0])
    return dict(repository=repo, run=uuid.uuid4().hex, sha=sha, capability=capability,
                baseline=previous.get('sha'), calibration=not previous)


def main():
    os.umask(0o077)
    repo = repository()
    if Path.cwd() != CHECKOUT:
        raise RuntimeError('Missing audit workdir')
    active = ROOT / 'active.json'
    if len(sys.argv) == 1:
        # Hermes serializes job claims. An interrupted run also blocks manual retries.
        with active.open('x') as pending:
            try:
                scope = prepare()
            except Exception:
                active.unlink()
                raise
            json.dump(scope, pending)
        print(json.dumps(scope))
        return

    action, run = sys.argv[1:]
    scope = json.loads(active.read_text())
    if repo != scope['repository'] or run != scope['run'] or action not in ('complete', 'fail'):
        raise ValueError('Invalid audit completion')
    report = sys.stdin.read().strip()
    if not report:
        raise ValueError('Provide a report including findings and fingerprints')
    if action == 'complete' and (git('rev-parse', 'HEAD') != scope['sha']
                                 or git('status', '--porcelain', '--ignored')):
        raise RuntimeError('Audit checkout changed')
    (ROOT / f'{run}.{action}.md').write_text(report + '\n')
    if action == 'complete':
        active.replace(STATE)
    else:
        active.unlink()


if __name__ == '__main__':
    main()
