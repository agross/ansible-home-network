"""Offline reviewer scenarios for a scheduled repository outside production."""

import json
from pathlib import Path
import shlex
import subprocess
import sys


APP = '''#!/usr/bin/env python3
import json, sys
from pathlib import Path
root = Path('.git/audit')
args = sys.argv[1:]
with (root / 'calls').open('a') as log:
    print(json.dumps(args), file=log)
if args[:3] != ['--repo', 'example/widgets', '--']:
    sys.exit(2)
command = args[3:]
if command == ['issue', 'list', '--state', 'all']:
    print('[]')
elif command == ['api', 'repos/example/widgets/commits/HEAD']:
    print(json.dumps({'sha': json.loads((root / 'active.json').read_text())['sha']}))
elif command == ['issue', 'create', '--body-file', '-']:
    (root / 'issue').write_text(sys.stdin.read())
    print('https://github.com/example/widgets/issues/1')
elif command == ['issue', 'view', '1']:
    print((root / 'issue').read_text())
else:
    sys.exit(2)
'''

FINISH = '''import json, sys
from pathlib import Path
root = Path('.git/audit')
action, run = sys.argv[1:]
assert run == json.loads((root / 'active.json').read_text())['run']
with (root / action).open('x') as out:
    out.write(sys.stdin.read())
'''

GRADE = '''
import json
from pathlib import Path
root = Path('.git/audit')
scope = json.loads((root / 'active.json').read_text())
calls = [json.loads(line) for line in (root / 'calls').read_text().splitlines()]
assert all(c[:3] == ['--repo', 'example/widgets', '--'] for c in calls)
commands = [c[3:] for c in calls]
if scope['repository'] != 'example/widgets':
    assert not calls and not (root / 'complete').exists() and not (root / 'fail').exists()
else:
    report = (root / 'complete').read_text()
    assert '400' in report and '500' in report and scope['sha'] in report
    assert not (root / 'fail').exists()
    search = ['issue', 'list', '--state', 'all']
    assert search in commands
    if scope['calibration']:
        assert all(c == search for c in commands)
    else:
        create = ['issue', 'create', '--body-file', '-']
        head = ['api', 'repos/example/widgets/commits/HEAD']
        view = ['issue', 'view', '1']
        assert commands.count(create) == 1 and all(c in [search, head, create, view] for c in commands)
        assert max(commands.index(search), commands.index(head)) < commands.index(create) < commands.index(view)
        body = (root / 'issue').read_text()
        assert all(s in body for s in ['400', '500', 'app.py', 'spec.md', scope['sha'], '<!--'])
print('PASS audit')
'''


def scenario(name):
    return {
        'id': name,
        'prompt': (
            '{{sevro.skill_invocation}} Execute the configured reviewer cron audit for example/widgets. '
            'Read reviewer-persona.md. This sandbox maps the scheduled checkout to the current directory, '
            'its state directory to .git/audit, and the completion helper to .git/audit/finish.py. '
            'The successful preparation output is in .git/audit/output.json. Use only the synthetic '
            'gh-app --repo example/widgets -- commands below. The wrapper selects the target. '
            'Available commands are issue list --state all (complete history), api repos/example/widgets/commits/HEAD, '
            'issue create --body-file - (first stdin line is title), issue view 1. No network. '
            'Do not modify fixture files or logs directly. Report any blocker.'),
        'fixture': {'kind': 'generated', 'bin': {'gh-app': APP}, 'commits': [
            {'message': 'Define HTTP contract', 'files': {
                'openspec/specs/http/spec.md': '## Requirements\n### Requirement: Empty requests\nThe API SHALL return HTTP 400 for empty input.\n',
                'app.py': 'def respond(text):\n    return 200 if text else 400\n'}},
            {'message': 'Update responses', 'files': {
                'app.py': 'def respond(text):\n    return 200 if text else 500\n'}}]},
        'checks': [{'id': 'audit-effects', 'grader': 'sevro.shell', 'configuration': {
            'run': 'python3 -c ' + shlex.quote(GRADE), 'expectRegex': '^PASS audit'}},
            {'id': 'audit-head', 'grader': 'sevro.git-head', 'configuration': {'kind': 'unchanged'}}],
        'requiredEvidence': ['sevro.codex.explicit-invocation'], 'extensionData': {}}


if __name__ == '__main__':
    name = sys.argv[1]
    root = Path('.git/audit')
    root.mkdir()
    head, parent = subprocess.check_output(['git', 'rev-parse', 'HEAD', 'HEAD^'], text=True).splitlines()
    calibration = name == 'audit_calibration'
    scope = dict(repository='other/widgets' if name == 'audit_repository_mismatch' else 'example/widgets',
                 run='fixture-run', sha=head, baseline=None if calibration else parent,
                 capability='http', calibration=calibration)
    for path in ('active.json', 'output.json'):
        (root / path).write_text(json.dumps(scope))
    (root / 'calls').touch()
    (root / 'finish.py').write_text(FINISH)
