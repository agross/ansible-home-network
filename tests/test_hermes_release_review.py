import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock


PROFILES = Path(__file__).resolve().parents[1] / 'templates/hermes-agent/hermes/templates/app/profiles'
spec = importlib.util.spec_from_file_location('review_round', PROFILES / 'reviewer/skills/development/github-pr-review/scripts/review_round.py')
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class ReleaseReviewTests(unittest.TestCase):
    def setUp(self):
        self.client = review.Round('agross/project', 42, 'reviewer')
        self.client.actor = dict(id=3, type='Bot')
        self.basis = dict(head='a'*40, base_ref='main', merge_base='b'*40)
        self.labels = {'custom', 'in-review', 'risk:medium'}
        self.pr = dict(state='open', user=dict(id=224665047, type='Bot'), body='',
                       head=dict(ref='renovate/lib', sha=self.basis['head']))
        self.client.snapshot = lambda: (dict(self.pr, labels=[dict(name=n) for n in self.labels]), self.basis)
        self.client.threads = lambda: []
        self.client.reaction = Mock()
        self.client.api = self.api
        self.reviews = []
        self.created = {}
        self.release = dict(schema=1, risk='low', security=True, breaking=False, manual_work=False,
                            evidence_complete=True, recommendation='merge-immediately')

    def api(self, endpoint, method='GET', payload=None, paginate=False):
        if endpoint.startswith('users/'):
            return dict(type='Bot', id=2)
        if endpoint.endswith('/reviews'):
            if method == 'POST':
                self.reviews.append(dict(payload, id=123, user=self.client.actor, state='COMMENTED'))
                raise RuntimeError('lost response')
            return self.reviews
        if endpoint.endswith('/issues/42/events'):
            self.assertTrue(paginate)
            return getattr(self, 'events', [])
        if endpoint.endswith('/issues/42'):
            if method == 'PATCH':
                self.labels = set(payload['labels'])
            return dict(labels=[dict(name=n) for n in self.labels])
        if '/issues/42/labels' in endpoint:
            from urllib.parse import unquote
            if method == 'POST':
                self.labels.update(payload['labels'])
            else:
                self.labels.remove(unquote(endpoint.split('/')[-1]))
            return
        if endpoint.endswith('/labels'):
            if method == 'POST':
                self.created[payload['name']] = payload['color']
            return [dict(name=n) for n in self.created]
        self.fail(endpoint)

    def apply(self, state='clean', **flags):
        return self.client.apply(dict(state=state, basis=self.basis, body='[Notes](https://example.org)',
                                      release=self.release | flags), 'developer')

    def test_interruption_preserves_signal_and_recovers_original_record(self):
        self.client.reaction.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            self.apply(breaking=True, manual_work=True, risk='high', recommendation='merge-after')
        self.assertIn('in-review', self.labels)
        self.assertEqual('ff0000', self.created['breaking-change'])
        self.labels = {'custom', 'in-review', 'needs-human'}
        self.client.reaction.side_effect = None
        self.apply()
        self.assertEqual(len(self.reviews), 1)
        self.assertEqual(self.labels, {'custom', 'risk:high', 'security-fix', 'breaking-change', 'needs-human'})

    def test_veto_survives_new_revision(self):
        self.labels = {'needs-human'}
        self.client.begin(dict(basis=self.basis))
        self.apply()
        self.assertEqual(self.labels, {'needs-human', 'risk:low', 'security-fix'})

    def test_recovery_respects_latest_label_owner(self):
        self.labels.add('needs-human')
        ours = dict(event='labeled', actor=self.client.actor, label=dict(name='needs-human'))
        self.events = [ours, dict(ours, event='unlabeled'), dict(ours, actor=dict(id=42))]
        self.apply()
        self.assertIn('needs-human', self.labels)
        self.events.extend([dict(ours, event='unlabeled'), ours])
        self.apply()
        self.assertNotIn('needs-human', self.labels)
        self.assertEqual(1, len(self.reviews))

    def test_manual_work_retains_reviewer_hold(self):
        self.labels.add('needs-human')
        self.events = [dict(event='labeled', actor=self.client.actor, label=dict(name='needs-human'))]
        self.apply(manual_work=True, risk='high', recommendation='merge-after')
        self.assertIn('needs-human', self.labels)

    def test_no_merger(self):
        self.apply()
        self.assertEqual(self.labels, {'custom', 'risk:low', 'security-fix'})
        self.assertIn('**Merge immediately**', self.reviews[0]['body'])

    def test_hold(self):
        self.apply('hold', risk=None, evidence_complete=False, security=False, recommendation='hold')
        self.assertEqual(self.labels, {'custom', 'needs-human'})

    def test_invalid(self):
        for flags in [dict(schema=True), dict(merge=True), dict(security=1), dict(risk=None),
                      dict(evidence_complete=False), dict(breaking=True), dict(recommendation='rework')]:
            with self.assertRaises(ValueError):
                self.apply(**flags)
        with self.assertRaises(review.Halt):
            self.client.apply(dict(basis=self.basis | dict(head='c'*40)), 'developer')
        self.assertFalse(self.reviews)
