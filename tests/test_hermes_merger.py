from concurrent.futures import ThreadPoolExecutor
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_hermes_release_review as reviewer


SCRIPTS = reviewer.PROFILES / 'merger/scripts'
spec = importlib.util.spec_from_file_location('merger_route', SCRIPTS / 'github_webhook.py')
route = importlib.util.module_from_spec(spec)
with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
    spec.loader.exec_module(route)
from policy import Merger, Permanent, ci_state

DEVELOPER = reviewer.PROFILES / 'developer/scripts'
developer_spec = importlib.util.spec_from_file_location('developer_route', DEVELOPER / 'github_webhook.py')
developer = importlib.util.module_from_spec(developer_spec)
with patch.object(sys, 'path', [str(DEVELOPER), *sys.path]):
    developer_spec.loader.exec_module(developer)


class MergerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.enterContext(patch.object(route, 'HOME', self.home))
        self.source = reviewer.ReleaseReviewTests()
        self.source.setUp()
        self.source.apply()
        self.sha = self.source.basis['head']
        self.repo = 'agross/project'
        self.config = dict(github_app=dict(app_slug='merger', installation_ids={'agross': 8, 'GROSSWEBER': 9}),
                           merger=dict(reviewer='reviewer', renovate_ids={'agross': 224665047, 'GROSSWEBER': 225894517}))
        self.pr = self.source.pr
        self.pr['head']['repo'] = dict(full_name=self.repo)
        self.pr.update(draft=False, commits=1, base=dict(ref='main', sha='d'*40, repo=dict(default_branch='main')),
                       mergeable=True, rebaseable=True, mergeable_state='behind')
        self.commit = dict(sha=self.sha, author=self.pr['user'], committer=dict(id=19864447),
                           commit=dict(verification=dict(verified=True)))
        self.commits = [self.commit]
        self.events, self.comments, self.writes, self.threads, self.statuses = [], [], [], [], []
        self.reactions = [dict(user=dict(id=3), content='+1')]
        self.checks = [dict(id=1, name='workflow', app=dict(id=7), status='completed', conclusion='success')]
        self.event = dict(repository=dict(full_name=self.repo), installation=dict(id=8), pull_request=dict(number=42))
        self.error = None
        self.path = self.home / 'hold.json'
        self.labels = self.source.labels
        self.reads = 0
        self.change = None

    def api(self, path, method='GET', data=None, pages=False):
        if path.startswith('users/'):
            return dict(id=3 if 'reviewer' in path else 4, type='Bot')
        if path == 'pulls/42':
            self.reads += 1
            if self.reads == 2 and self.change:
                self.change()
            return dict(self.pr, labels=[dict(name=n) for n in self.labels])
        if path.startswith('compare/'):
            return dict(merge_base_commit=dict(sha=self.source.basis['merge_base']))
        if path == 'graphql':
            page = dict(nodes=self.threads, pageInfo=dict(hasNextPage=False))
            return dict(data=dict(repository=dict(pullRequest=dict(reviewThreads=page))))
        if pages:
            return {'commits': self.commits, 'reviews': self.source.reviews, 'events': self.events,
                    'comments': self.comments, 'reactions': self.reactions, 'pulls': [dict(self.pr, number=42)],
                    'statuses': self.statuses, 'check-runs': self.checks}[path.split('?')[0].split('/')[-1]]
        self.writes.append((path, method, data))
        if path.endswith('/labels'):
            self.labels.add('needs-human')
            self.events.append(dict(id=len(self.events)+1, actor=dict(id=4), event='labeled', label=dict(name='needs-human')))
        elif path.endswith('/labels/needs-human'):
            self.labels.remove('needs-human')
        elif path.endswith('/comments'):
            self.comments.append(dict(data, user=dict(id=4)))
        elif path.endswith('/merge'):
            self.assertEqual((method, data), ('PUT', dict(sha=self.sha, merge_method='rebase')))
            if self.error:
                raise self.error
            self.pr.update(state='closed', merged=True)
            return dict(merged=True)
        else:
            self.fail(path)

    def decide(self, expected=None):
        return Merger(self.repo, 42, self.api, self.config, self.path).run(expected)

    def test_concurrent_replays(self):
        with patch.object(route, 'GitHub') as github, ThreadPoolExecutor(3) as pool:
            github.return_value.side_effect = self.api
            list(pool.map(lambda _: route.dispatch(self.event, self.config), range(3)))
            github.return_value.verify_identity.assert_called_with('merger')
        self.assertEqual(len(self.writes), 1)
        records = [json.loads(s) for s in (self.home / 'logs/decisions.log').read_text().splitlines()]
        self.assertCountEqual([r['outcome'] for r in records], ['merged', 'ignore', 'ignore'])
        self.assertEqual(records[0]['sha'], self.sha)

    def test_route_never_dispatches_agent(self):
        (self.home / 'config.yaml').write_text(json.dumps(self.config))
        for error in (None, ValueError('secret'), subprocess.TimeoutExpired('secret', 1)):
            with patch.object(route, 'dispatch', side_effect=error), patch('sys.stdin', io.StringIO('{}')), patch('sys.stdout', io.StringIO()) as out:
                route.main()
                self.assertEqual(json.loads(out.getvalue()), {'__hermes_ignore__': True})
        self.assertNotIn('secret', (self.home / 'logs/decisions.log').read_text())
        self.event['installation']['id'] = 9
        with patch.object(route, 'GitHub') as github:
            route.dispatch(self.event, self.config)
            github.assert_not_called()

    def test_wrong_profile_never_writes(self):
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '{"app":{"slug":"developer"}}')) as call:
            route.dispatch(self.event, self.config)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.kwargs['env']['HERMES_HOME'], str(self.home))

    def test_github_requests_use_merger_gh_app(self):
        api = route.GitHub(self.repo)
        for path, method, data, endpoint in [
            ('pulls/42', 'GET', None, 'repos/agross/project/pulls/42'),
            ('users/reviewer%5Bbot%5D', 'GET', None, 'users/reviewer%5Bbot%5D'),
            ('graphql', 'POST', {'query': 'query { viewer { login } }'}, 'graphql'),
            ('issues/42/labels/needs-human', 'DELETE', None, 'repos/agross/project/issues/42/labels/needs-human'),
            ('pulls/42/merge', 'PUT', dict(sha=self.sha, merge_method='rebase'), 'repos/agross/project/pulls/42/merge'),
        ]:
            with self.subTest(path=path), patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '{}')) as call:
                api(path, method, data)
                args = ['gh-app', '--repo', self.repo, '--', 'api', '--method', method]
                if data is not None:
                    args.extend(['--input', '-'])
                    self.assertEqual(json.loads(call.call_args.kwargs['input']), data)
                self.assertEqual(call.call_args.args[0], [*args, endpoint])
                self.assertEqual(call.call_args.kwargs['env']['HERMES_HOME'], str(self.home))

    def test_gh_app_failure_has_no_fallback(self):
        failure = subprocess.CompletedProcess([], 1, '', 'HTTP 401')
        with patch.object(subprocess, 'run', return_value=failure) as call:
            with self.assertRaises(Permanent):
                route.GitHub(self.repo)('pulls/42')
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0][0], 'gh-app')

    def test_pagination_and_profile(self):
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '[{"check_runs":[1]},{"check_runs":[2]}]')) as call:
            self.assertEqual(route.GitHub(self.repo)('checks', pages=True), [1, 2])
            self.assertIn('--paginate', call.call_args.args[0])
            self.assertEqual(call.call_args.kwargs['env']['HERMES_HOME'], str(self.home))
        self.assertEqual(list(route.targets(dict(check_suite=dict(head_sha=self.sha)), self.api)), [(42, self.sha)])
        self.assertEqual(list(route.targets(dict(sha='e'*40), self.api)), [])

    def test_other_owner(self):
        self.repo = self.pr['head']['repo']['full_name'] = 'GROSSWEBER/project'
        self.pr['user']['id'] = 225894517
        self.assertEqual(self.decide()[0], 'merged')

    def test_provenance(self):
        self.commits.insert(0, dict(self.commit, author=dict(id=5)))
        self.pr['commits'] = 2
        self.assertEqual(self.decide()[1], 'provenance')
        self.commits[0]['author'] = None
        self.assertEqual(self.decide()[1], 'provenance')
        self.commits.pop(0)
        self.pr['commits'] = 1
        self.commit['commit']['verification']['verified'] = False
        self.assertEqual(self.decide()[1], 'provenance')
        self.assertEqual(len(self.comments), 1)

    def test_scope_and_stale(self):
        self.assertEqual(self.decide('e'*40)[1], 'stale')
        for target, key, value in [(self.pr, 'draft', True), (self.pr['head'], 'ref', 'feature'),
                                   (self.pr['head'], 'repo', dict(full_name='fork/project')), (self.pr['base'], 'ref', 'dev')]:
            with patch.dict(target, {key: value}):
                self.assertEqual(self.decide()[0], 'ignore')
        self.assertFalse(self.writes)

    def test_early_review_dismissal_and_resolution(self):
        self.labels.add('in-review')
        self.assertEqual(self.decide()[0], 'wait')
        self.labels.remove('in-review')
        review = self.source.reviews[0]
        for override in [dict(user=dict(id=7)), dict(state='DISMISSED'), dict(commit_id='old')]:
            with patch.dict(review, override):
                self.assertEqual(self.decide()[0], 'wait')
        self.threads.append(dict(isResolved=False))
        self.assertEqual(self.decide()[1], 'discussion')
        self.threads.clear()
        self.source.reviews.append(dict(user=dict(id=9), state='CHANGES_REQUESTED'))
        self.assertEqual(self.decide()[1], 'discussion')
        self.source.reviews[-1]['state'] = 'DISMISSED'
        self.assertEqual(self.decide()[0], 'merged')

    def test_malformed(self):
        review = self.source.reviews[0]
        for before, after in [('"schema":1', '"schema":true'), ('"schema":1', '"schema":1,"schema":1'),
                              ('merge-immediately', 'hold'), ('base-ref=main', 'base-ref=dev'), ('risk: low', 'risk: high')]:
            with patch.dict(review, body=review['body'].replace(before, after)):
                self.assertEqual(self.decide()[1], 'assessment')
        self.assertIn('needs-human', self.labels)
        self.assertFalse(self.comments)

    def developer_delivery(self):
        payload = dict(self.event, action='submitted', review=self.source.reviews[0], pull_request=self.pr)
        self.assertEqual(developer.dispatch(payload), {'__hermes_ignore__': True})

    def test_manual_migration(self):
        self.source.reviews.clear()
        self.source.apply(risk='high', manual_work=True, breaking=True, recommendation='merge-after')
        self.developer_delivery()
        self.assertEqual(self.decide()[1], 'assessment')
        self.assertIn('needs-human', self.labels)
        self.assertFalse(self.comments)

    def test_ci_first(self):
        review = self.source.reviews.pop()
        self.assertEqual(self.decide()[1], 'await-review')
        self.source.reviews.append(review)
        self.developer_delivery()
        self.assertEqual(self.decide()[0], 'merged')
        self.assertEqual(len(self.writes), 1)

    def test_review_first(self):
        self.developer_delivery()
        self.statuses.append(dict(context='build', id=2, state='pending'))
        self.assertEqual(self.decide()[1], 'pending')
        self.statuses.insert(0, dict(context='build', id=3, state='success'))
        self.assertEqual(self.decide()[0], 'merged')

    def test_ci_rerun(self):
        self.assertEqual(ci_state([], []), 'absent')
        for conclusion in ('neutral', 'skipped', 'failure', 'cancelled'):
            self.checks[0]['conclusion'] = conclusion
            self.assertEqual(self.decide()[0], 'human')
            self.assertIn('needs-human', self.labels)
        self.checks.insert(0, dict(self.checks[0], id=2, conclusion='success'))
        self.assertEqual(self.decide()[0], 'merged')
        self.assertNotIn('needs-human', self.labels)

    def test_veto_and_lost_evidence(self):
        self.checks[0]['conclusion'] = 'failure'
        self.decide()
        self.checks[0]['conclusion'] = 'success'
        self.events.append(dict(self.events[0], id=2, actor=dict(id=77)))
        self.assertEqual(self.decide()[1], 'veto')
        self.events.pop()
        self.path.unlink()
        self.assertEqual(self.decide()[1], 'veto')
        self.labels.remove('needs-human')
        self.assertEqual(self.decide()[0], 'merged')

    def test_other_blocker(self):
        self.checks.clear()
        self.decide()
        self.statuses.append(dict(context='build', state='success', id=1))
        self.source.reviews[0]['body'] = 'invalid'
        self.assertEqual(self.decide()[1], 'assessment')
        self.assertFalse(self.path.exists())
        self.assertIn('needs-human', self.labels)

    def test_race_and_conflict(self):
        self.pr['mergeable'] = False
        self.assertEqual(self.decide()[0], 'wait')
        self.pr['mergeable'] = True
        self.reads = 0
        self.change = lambda: self.pr['head'].update(sha='e'*40)
        self.assertEqual(self.decide()[1], 'stale')
        self.assertFalse(self.writes)

    def test_merge_failures(self):
        self.error = RuntimeError()
        self.assertEqual(self.decide()[1], 'unconfirmed')
        self.assertNotIn('needs-human', self.labels)
        self.error = Permanent()
        self.assertEqual(self.decide()[1], 'merge-denied')
        self.assertEqual(self.decide()[1], 'veto')
        self.assertEqual(len(self.comments), 1)

    def test_ambiguous_success(self):
        original = self.api
        def lost(path, *args, **kwargs):
            result = original(path, *args, **kwargs)
            if path.endswith('/merge'):
                raise TimeoutError
            return result
        self.api = lost
        self.assertEqual(self.decide()[1], 'readback')
        self.assertEqual(len(self.writes), 1)
