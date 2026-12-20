"""Run inside the Hermes image with a disposable HERMES_HOME, never a live profile."""

import json
import os
from pathlib import Path
import subprocess
import sys

import yaml


def main():
    home = Path(os.environ['HERMES_HOME'])
    config = home / 'config.yaml'
    with config.open('x') as stream:
        json.dump({'merger': {'enabled': True}, 'github_app': {'installation_ids': {'fixture': 7}}}, stream)
    event = dict(repository=dict(full_name='fixture/project'), installation=dict(id=7),
                 pull_request=dict(number=42))
    result = subprocess.run([sys.executable, home / 'scripts/github_webhook.py'],
                            input=json.dumps(event), text=True, capture_output=True, check=True, timeout=5)
    assert json.loads(result.stdout) == {'queued': True}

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


if __name__ == '__main__':
    main()
