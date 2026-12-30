"""Run inside the Hermes image with a disposable HERMES_HOME, never a live profile."""

import json
import os
from pathlib import Path
import subprocess
import sys

import yaml


def enqueue(home, event):
    result = subprocess.run([sys.executable, home / 'scripts/github_webhook.py'],
                            input=json.dumps(event), text=True, capture_output=True, check=True, timeout=5)
    assert json.loads(result.stdout) == {'queued': True}


def main():
    home = Path(os.environ['HERMES_HOME'])
    config = home / 'config.yaml'
    with config.open('x') as stream:
        json.dump({'merger': {'enabled': True}, 'github_app': {'installation_ids': {'fixture': 7}}}, stream)
    event = dict(repository=dict(full_name='fixture/project'), installation=dict(id=7),
                 pull_request=dict(number=42))
    enqueue(home, event)

    # Withdraw installation access before the worker starts. No credentials or GitHub calls.
    config.write_text('merger: {enabled: true}\ngithub_app: {installation_ids: {}}')
    from cron.jobs import create_job
    from tools.cronjob_tools import execute_job_for_event

    task, = yaml.safe_load((home / 'cron-jobs.yml').read_text())
    job, = [item['job'] for item in task['loop'] if item['profile'] == 'merger']
    assert job['no_agent'] and job['deliver'] == 'local'
    create_job(prompt=None, **job)
    run = execute_job_for_event(job['name'], 'Synthetic webhook')
    assert run['success'], run
    record = json.loads((home / 'logs/decisions.log').read_text())
    assert record['reason'] == 'installation', record
    print('PASS: script-only webhook job rechecked installation access.')

    config.write_text(json.dumps(dict(
        github_app=dict(app_slug='merger', installation_ids={'fixture': 7}),
        merger=dict(enabled=True, reviewer='reviewer', renovate_ids={'fixture': 2}))))
    log = home / 'logs/decisions.log'
    writes = home / 'writes.jsonl'
    writes.touch()
    for head, edited, labels, outcome, reason in [
        ('c', True, [], 'ignore', 'human-edit'),
        ('d', True, ['needs-human'], 'human', 'veto'),
        ('e', True, ['needs-human'], 'human', 'veto'),
        ('a', False, ['needs-human'], 'human', 'veto'),
        ('a', False, [], 'merged', 'rebase'),
    ]:
        sha = head * 40
        (home / 'case.json').write_text(json.dumps(dict(sha=sha, edited=edited, labels=labels)))
        before = len(log.read_text().splitlines())
        enqueue(home, dict(event, action='synchronize'))
        run = execute_job_for_event(job['name'], 'Synthetic push')
        assert run['success'], run
        line, = log.read_text().splitlines()[before:]
        decision = json.loads(line)
        assert decision == dict(repository='fixture/project', pr=42, sha=sha,
                                outcome=outcome, reason=reason), decision
        requests = [json.loads(line) for line in writes.read_text().splitlines()]
        if outcome == 'merged':
            (method, path, body), = requests
            assert (method, path) == ('PUT', 'pulls/42/merge'), requests
            assert json.loads(body) == dict(sha=sha, merge_method='rebase'), requests
        else:
            assert not requests, requests
        print(f'PASS: {sha[:7]} {outcome} {reason}')


if __name__ == '__main__':
    main()
