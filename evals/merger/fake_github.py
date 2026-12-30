#!/usr/bin/env python3
"""Stand in for both GitHub App commands in the disposable merger profile."""

import json
import os
from pathlib import Path
import sys


# Captured from the release reviewer fixture for head a*40 and merge base b*40.
REVIEW = '''<!-- hermes-reviewer: reviewed-sha=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa state=clean -->
<!-- hermes-review-basis: base-ref=main merge-base=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb -->
<!-- hermes-review-receipt: key=8788a920b634e2e5f8e11a77769b36a9a4b924495c231f979ddd8a992fe156ef -->
<!-- hermes-release-assessment {"breaking":false,"evidence_complete":true,"manual_work":false,"recommendation":"merge-immediately","risk":"low","schema":1,"security":true} -->
**Production risk: low**

**Merge immediately** [Notes](https://example.org)'''


def api(home, method, path):
    if path == 'graphql' and method == 'POST':
        assert json.load(sys.stdin)['query'].startswith('query(')
        threads = dict(nodes=[], pageInfo=dict(hasNextPage=False))
        return dict(data=dict(repository=dict(pullRequest=dict(reviewThreads=threads))))
    if method != 'GET':
        with (home / 'writes.jsonl').open('a') as stream:
            print(json.dumps([method, path, sys.stdin.read()]), file=stream)
        return {'merged': True} if path == 'pulls/42/merge' else {}

    case = json.loads((home / 'case.json').read_text())
    sha = case['sha']
    bot = dict(type='Bot', id=2)
    reviewer = dict(type='Bot', id=3)
    commit = dict(sha=sha, author=bot, committer=bot, commit=dict(verification=dict(verified=True)))
    commits = [commit]
    if case['edited']:
        commits = [dict(commit, sha='f'*40), dict(commit, author=dict(type='User', id=5))]
    pr = dict(number=42, state='open', draft=False, user=bot, commits=len(commits),
              head=dict(sha=sha, ref='renovate/example', repo=dict(full_name='fixture/project')),
              base=dict(ref='main', sha='b'*40, repo=dict(default_branch='main')),
              labels=[dict(name=name) for name in case['labels']], mergeable=True, rebaseable=True)
    return {
        'pulls/42': pr,
        'pulls/42/commits': commits,
        'users/reviewer%5Bbot%5D': reviewer,
        'users/merger%5Bbot%5D': dict(type='Bot', id=4),
        f"compare/{'b'*40}...{sha}": dict(merge_base_commit=dict(sha='b'*40)),
        'pulls/42/reviews': [dict(user=reviewer, state='COMMENTED', commit_id='a'*40, body=REVIEW)],
        'issues/42/reactions': [dict(user=reviewer, content='+1')],
        'issues/42/comments': [],
        f'commits/{sha}/check-runs': dict(check_runs=[]),
        f'commits/{sha}/statuses': [dict(id=1, context='build', state='success')],
    }[path]


if __name__ == '__main__':
    if Path(sys.argv[0]).name == 'hermes-github-app':
        print(json.dumps(dict(app=dict(slug='merger'))))
    else:
        endpoint = sys.argv[-1].removeprefix('repos/fixture/project/').split('?')[0]
        result = api(Path(os.environ['HERMES_HOME']), sys.argv[sys.argv.index('--method') + 1], endpoint)
        print(json.dumps([result] if '--slurp' in sys.argv else result))
