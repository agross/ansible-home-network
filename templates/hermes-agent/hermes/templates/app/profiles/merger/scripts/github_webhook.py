"""Queue authenticated merger events for a script-only Hermes job."""

from contextlib import closing, suppress
import fcntl
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import sqlite3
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


def valid_number(number):
    return type(number) is int and number > 0


def commit_sha(event):
    sha = (event.get('check_run') or event.get('check_suite') or {}).get('head_sha') or event.get('sha')
    return sha if isinstance(sha, str) and len(sha) in (40, 64) and re.fullmatch('[a-f0-9]+', sha) else None


def targets(event, api):
    if 'pull_request' in event:
        yield event['pull_request']['number'], None
        return
    sha = commit_sha(event)
    if not sha:
        return
    for pr in api(f'commits/{sha}/pulls?per_page=100', pages=True):
        if pr['state'] == 'open' and pr['head']['sha'] == sha:
            yield pr['number'], sha


def authorized(event, config):
    repo = event['repository']['full_name']
    if not re.fullmatch(r'[\w.-]+/[\w.-]+', repo):
        return
    if config['merger']['enabled'] is not True:
        log(repo, None, None, 'ignore', 'disabled')
        return False
    owner = repo.split('/')[0]
    installations = {name.casefold(): value for name, value in config['github_app']['installation_ids'].items()}
    if owner.casefold() not in installations or int(installations[owner.casefold()]) != event['installation']['id']:
        log(repo, None, None, 'ignore', 'installation')
        return False
    return True


def dispatch(event, config):
    if not authorized(event, config):
        return
    repo = event['repository']['full_name']
    api = GitHub(repo)
    retry = False
    try:
        api.verify_identity(config['github_app']['app_slug'])
    except ValueError as error:
        log(repo, None, None, 'ignore', type(error).__name__)
        return False
    for number, expected in targets(event, api):
        if not valid_number(number):
            continue
        root = HOME / 'decisions' / repo.replace('/', '@')
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (root / f'{number}.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            merger = Merger(repo, number, api, config, root / f'{number}.json')
            try:
                outcome, reason = merger.run(expected)
            except Exception as error:
                retry |= isinstance(error, (OSError, RuntimeError, subprocess.TimeoutExpired))
                outcome, reason = 'wait', type(error).__name__
            retry |= reason == 'unconfirmed'
            log(repo, number, merger.sha, outcome, reason)
    return retry


def configuration():
    return yaml.safe_load((HOME / 'config.yaml').read_text())


def database():
    db = sqlite3.connect(HOME / 'merge-queue.sqlite3', timeout=2, isolation_level=None)
    db.execute('CREATE TABLE IF NOT EXISTS pending (id INTEGER PRIMARY KEY AUTOINCREMENT, '
               'event TEXT UNIQUE, attempts INTEGER DEFAULT 0)')
    return db


def enqueue(event):
    if not authorized(event, configuration()):
        return False
    item: dict[str, object] = {
        'repository': {'full_name': event['repository']['full_name']},
        'installation': {'id': event['installation']['id']},
    }
    if 'pull_request' in event:
        number = event['pull_request']['number']
        if not valid_number(number):
            return False
        item['pull_request'] = dict(number=number)
    else:
        sha = commit_sha(event)
        if not sha:
            return False
        item['sha'] = sha
    with closing(database()) as db:
        # A fresh ID keeps arrivals during evaluation safe from the worker's delete.
        db.execute('INSERT OR REPLACE INTO pending(event) VALUES (?)', (json.dumps(item),))
    return True


def drain():
    with (HOME / 'merge-queue.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        with closing(database()) as db:
            rows = db.execute('SELECT id, event, attempts FROM pending ORDER BY attempts, id').fetchall()
            for key, raw, attempts in rows:
                event = json.loads(raw)
                repo = event['repository']['full_name']
                number = event.get('pull_request', {}).get('number')
                # Count even an interrupted run. Skip rows replaced since the snapshot.
                if attempts < 3:
                    claim = db.execute('UPDATE pending SET attempts = attempts + 1 WHERE id = ?', (key,))
                    if not claim.rowcount:
                        continue
                    try:
                        retry = dispatch(event, configuration())
                    except Exception as error:
                        log(repo, number, event.get('sha'), 'wait', type(error).__name__)
                        retry = True
                    if retry and attempts < 2:
                        continue
                else:
                    retry = True
                if retry:
                    log(repo, number, event.get('sha'), 'exhausted', 'retry-limit')
                db.execute('DELETE FROM pending WHERE id = ?', (key,))


def main():
    try:
        if enqueue(json.load(sys.stdin)):
            print('{"queued":true}')
            return
    except Exception as error:
        with suppress(OSError):
            log(None, None, None, 'admission-failed', type(error).__name__)
    print('{"__hermes_ignore__":true}')


if __name__ == '__main__':
    main()
