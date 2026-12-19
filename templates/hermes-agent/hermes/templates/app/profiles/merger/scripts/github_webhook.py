"""Deterministic merger route. Only the Hermes ignore sentinel may reach stdout."""

import fcntl
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml

from policy import Merger, Permanent


HOME = Path(__file__).resolve().parents[1]


def log(repo, number, sha, outcome, reason):
    directory = HOME / 'logs'
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        handler = RotatingFileHandler(directory / 'decisions.log', maxBytes=5 * 1024**2, backupCount=3)
        try:
            record = logging.makeLogRecord({'msg': json.dumps(dict(repository=repo, pr=number,
                sha=sha, outcome=outcome, reason=reason))})
            handler.emit(record)
        finally:
            handler.close()


class GitHub:
    def __init__(self, repo):
        self.repo = repo

    def verify_identity(self, slug):
        status = subprocess.run(['hermes-github-app', 'status', '--repo', self.repo],
                                env={**os.environ, 'HERMES_HOME': str(HOME)}, capture_output=True,
                                text=True, timeout=20, check=True)
        if not slug or json.loads(status.stdout)['app']['slug'] != slug:
            raise ValueError('unexpected App')

    def __call__(self, path, method='GET', data=None, pages=False):
        endpoint = path if path.startswith('users/') or path == 'graphql' else f'repos/{self.repo}/{path}'
        args = ['gh-app', '--repo', self.repo, '--', 'api', '--method', method]
        if pages:
            args.extend(['--paginate', '--slurp'])
        if data is not None:
            args.extend(['--input', '-'])
        try:
            result = subprocess.run([*args, endpoint], env={**os.environ, 'HERMES_HOME': str(HOME)},
                                    input=json.dumps(data) if data is not None else '', text=True,
                                    capture_output=True, timeout=20)
        except subprocess.TimeoutExpired as error:
            raise TimeoutError from error
        if result.returncode:
            if re.search(r'HTTP (401|403|405|422)\b', result.stderr) and 'rate limit' not in result.stderr.lower():
                raise Permanent
            raise RuntimeError('API failure')
        response = json.loads(result.stdout or 'null')
        if pages:
            return [item for page in response for item in (page['check_runs'] if isinstance(page, dict) else page)]
        return response


def targets(event, api):
    if 'pull_request' in event:
        yield event['pull_request']['number'], None
        return
    sha = (event.get('check_run') or event.get('check_suite') or {}).get('head_sha') or event.get('sha')
    if not re.fullmatch('[a-f0-9]{40,64}', sha or ''):
        return
    for pr in api(f'commits/{sha}/pulls?per_page=100', pages=True):
        if pr['state'] == 'open' and pr['head']['sha'] == sha:
            yield pr['number'], sha


def dispatch(event, config):
    repo = event['repository']['full_name']
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', repo):
        return
    owner = repo.split('/')[0]
    installations = {name.casefold(): value for name, value in config['github_app']['installation_ids'].items()}
    if owner.casefold() not in installations or int(installations[owner.casefold()]) != event['installation']['id']:
        return log(repo, None, None, 'ignore', 'installation')
    api = GitHub(repo)
    try:
        api.verify_identity(config['github_app']['app_slug'])
    except Exception as error:
        return log(repo, (event.get('pull_request') or {}).get('number'), None, 'wait', type(error).__name__)
    for number, expected in targets(event, api):
        if type(number) is not int or number < 1:
            continue
        root = HOME / 'decisions' / repo.replace('/', '@')
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (root / f'{number}.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            merger = Merger(repo, number, api, config, root / f'{number}.json')
            try:
                outcome, reason = merger.run(expected)
            except Exception as error:
                outcome, reason = 'wait', type(error).__name__
            log(repo, number, merger.sha, outcome, reason)


def main():
    try:
        dispatch(json.load(sys.stdin), yaml.safe_load((HOME / 'config.yaml').read_text()))
    except Exception as error:
        log(None, None, None, 'wait', type(error).__name__)
    finally:
        print('{"__hermes_ignore__":true}')


if __name__ == '__main__':
    main()
