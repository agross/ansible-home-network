"""Evaluate current GitHub evidence independently of delivery order."""

import hashlib
import json
from urllib.parse import quote


class Permanent(Exception):
    """GitHub denied a write or disallowed this merge method."""


def assessment(body, basis):
    lines = body.replace('\r\n', '\n').splitlines()
    prefix = '<!-- hermes-release-assessment '
    if len(lines) < 7 or any(body.count('<!-- hermes-' + key) != 1 for key in
            ('reviewer:', 'review-basis:', 'review-receipt:', 'release-assessment')):
        return False
    try:
        record = json.loads(lines[3].removeprefix(prefix).removesuffix(' -->'))
    except ValueError:
        return False
    # Compare canonical encodings, including JSON types. Duplicate keys cannot round-trip.
    for advice, heading in [('merge-immediately', 'Merge immediately'), ('merge-normally', 'Merge normally')]:
        for security in (True, False):
            allowed = dict(schema=1, risk='low', security=security, breaking=False,
                           manual_work=False, evidence_complete=True, recommendation=advice)
            if record != allowed or lines[3] != prefix + json.dumps(allowed, sort_keys=True, separators=(',', ':')) + ' -->':
                continue
            draft = dict(basis=basis, state='clean', body='\n'.join(lines[3:]), comments=[])
            digest = hashlib.sha256(json.dumps(draft, sort_keys=True).encode()).hexdigest()
            return (lines[0] == f"<!-- hermes-reviewer: reviewed-sha={basis['head']} state=clean -->"
                    and lines[1] == f"<!-- hermes-review-basis: base-ref={quote(basis['base_ref'], safe='')} merge-base={basis['merge_base']} -->"
                    and lines[2] == f'<!-- hermes-review-receipt: key={digest} -->'
                    and lines[4:6] == ['**Production risk: low**', '']
                    and lines[6].startswith(f'**{heading}** '))
    return False


def ci_state(checks, statuses):
    latest = {}
    for run in checks:
        key = ('check', run['app']['id'], run['name'])
        value = run['conclusion'] if run['status'] == 'completed' else 'pending'
        if key not in latest or latest[key][0] < run['id']:
            latest[key] = run['id'], value
    for status in statuses:
        key = ('status', status['context'])
        if key not in latest or latest[key][0] < status['id']:
            latest[key] = status['id'], status['state']
    values = {value for _, value in latest.values()}
    if values - {'success', 'neutral', 'skipped', 'pending'}:
        return 'failed'
    if 'pending' in values:
        return 'pending'
    return 'success' if 'success' in values else 'absent'


class Merger:
    def __init__(self, repo, number, api, config, path):
        self.repo, self.number, self.api, self.config, self.path = repo, number, api, config, path
        self.pull, self.issue = f'pulls/{number}', f'issues/{number}'
        self.sha = None
        self.labels = set()

    def bot(self, slug):
        user = self.api('users/' + quote(slug + '[bot]', safe=''))
        if user['type'] != 'Bot' or not user['id']:
            raise ValueError('unverified identity')
        return user['id']

    def threads_open(self):
        owner, name = self.repo.split('/')
        query = '''query($owner:String!,$name:String!,$number:Int!,$after:String){
          repository(owner:$owner,name:$name){pullRequest(number:$number){
            reviewThreads(first:100,after:$after){nodes{isResolved} pageInfo{hasNextPage endCursor}}}}}'''
        after, seen = None, set()
        while True:
            result = self.api('graphql', 'POST', dict(query=query, variables=dict(
                owner=owner, name=name, number=self.number, after=after)))
            if result.get('errors'):
                raise RuntimeError('incomplete threads')
            page = result['data']['repository']['pullRequest']['reviewThreads']
            if any(node['isResolved'] is not True for node in page['nodes']):
                return True
            if not page['pageInfo']['hasNextPage']:
                return False
            after = page['pageInfo']['endCursor']
            if not after or after in seen:
                raise ValueError('invalid cursor')
            seen.add(after)

    def review(self, basis):
        reviewer = self.bot(self.config['merger']['reviewer'])
        matches, votes = [], {}
        for item in self.api(self.pull + '/reviews?per_page=100', pages=True):
            actor, state = item['user']['id'], item['state']
            if state in ('APPROVED', 'CHANGES_REQUESTED'):
                votes[actor] = state
            if actor == reviewer and item['commit_id'] == self.sha and state != 'DISMISSED':
                matches.append(item)
        if 'CHANGES_REQUESTED' in votes.values() or self.threads_open():
            return 'discussion'
        if not matches:
            return 'await-review'
        if len(matches) != 1 or matches[0]['state'] != 'COMMENTED' or not assessment(matches[0]['body'], basis):
            return 'assessment'
        reactions = self.api(self.issue + '/reactions?per_page=100', pages=True)
        if [r['content'] for r in reactions if r['user']['id'] == reviewer and r['content'] in ('+1', '-1', 'eyes')] != ['+1']:
            return 'finalizing'
        return None

    def provenance_blocker(self, pr):
        owners = {name.casefold(): value for name, value in self.config['merger']['renovate_ids'].items()}
        bot = owners.get(self.repo.split('/')[0].casefold())
        if not bot or pr['user']['id'] != bot or pr['user']['type'] != 'Bot':
            return 'provenance'
        commits = self.api(self.pull + '/commits?per_page=100', pages=True)
        if any((c.get('author') or {}).get('type') == 'User'
               or ((c.get('committer') or {}).get('type') == 'User' and c['committer']['id'] != 19864447)
               for c in commits):
            return 'human-edit'
        # GitHub web-flow (19864447) commits App-authored changes made via the API.
        if not commits or len(commits) != pr['commits'] or commits[-1]['sha'] != self.sha:
            return 'provenance'
        if not all((c.get('author') or {}).get('id') == bot
                   and (c.get('committer') or {}).get('id') in (bot, 19864447)
                   and c['commit'].get('verification', {}).get('verified') is True for c in commits):
            return 'provenance'
        return None

    def label_event(self):
        events = [e for e in self.api(self.issue + '/events?per_page=100', pages=True)
                  if e['event'] in ('labeled', 'unlabeled') and e['label']['name'] == 'needs-human']
        if not events or events[-1]['event'] != 'labeled':
            return None
        if events[-1]['actor']['id'] == self.bot(self.config['github_app']['app_slug']):
            return events[-1]['id']
        return None

    def owns_ci_hold(self):
        if not self.path.exists():
            return False
        event = self.label_event()
        return event and json.loads(self.path.read_text()) == dict(event=event, reason='ci', sha=self.sha)

    def hold(self, reason):
        ci = reason.startswith('ci-')
        if not ci:
            self.path.unlink(missing_ok=True)
        if 'needs-human' not in self.labels:
            self.api(self.issue + '/labels', 'POST', {'labels': ['needs-human']})
            if ci and (event := self.label_event()):
                self.path.write_text(json.dumps(dict(event=event, reason='ci', sha=self.sha)))
        if reason in ('merge-denied', 'provenance'):
            marker = f'<!-- hermes-merger {self.sha} {reason} -->'
            actor = self.bot(self.config['github_app']['app_slug'])
            comments = self.api(self.issue + '/comments?per_page=100', pages=True)
            if not any(c['user']['id'] == actor and marker in c['body'] for c in comments):
                why = ('GitHub denied the rebase. Check App permissions and repository rules.' if reason == 'merge-denied'
                       else 'Could not verify Renovate ownership of the PR and every commit. Review manually.')
                self.api(self.issue + '/comments', 'POST', {'body': marker + '\n' + why})
        return 'human', reason

    def evaluate(self, expected):
        pr = self.api(self.pull)
        self.sha = pr['head']['sha']
        if expected and self.sha != expected:
            return 'ignore', 'stale'
        if pr['state'] != 'open' or pr['draft'] or not pr['head']['ref'].startswith('renovate/'):
            return 'ignore', 'scope'
        self.labels = {label['name'] for label in pr['labels']}
        if ((pr['head']['repo'] or {}).get('full_name') != self.repo
                or pr['base']['ref'] != pr['base']['repo']['default_branch'] or pr.get('auto_merge')):
            return 'ignore', 'scope'
        if 'needs-human' in self.labels and not self.owns_ci_hold():
            return 'human', 'veto'
        blocker = self.provenance_blocker(pr)
        if blocker == 'human-edit':
            return 'ignore', blocker
        if blocker:
            return self.hold(blocker)
        comparison = self.api(f"compare/{pr['base']['sha']}...{self.sha}")
        basis = dict(head=self.sha, merge_base=comparison['merge_base_commit']['sha'], base_ref=pr['base']['ref'])
        reason = self.review(basis)
        if reason == 'assessment' and 'in-review' not in self.labels:
            return self.hold(reason)
        checks = self.api(f'commits/{self.sha}/check-runs?filter=all&per_page=100', pages=True)
        statuses = self.api(f'commits/{self.sha}/statuses?per_page=100', pages=True)
        ci = ci_state(checks, statuses)
        if ci == 'failed' or (ci == 'absent' and not reason and 'in-review' not in self.labels):
            return self.hold('ci-' + ci)
        if reason or 'in-review' in self.labels or ci != 'success':
            return 'wait', reason or ('finalizing' if 'in-review' in self.labels else ci)
        if pr.get('mergeable') is not True or pr.get('rebaseable') is not True:
            return 'wait', 'conflict-or-unknown'
        if 'needs-human' in self.labels:
            if not self.owns_ci_hold():
                return 'human', 'veto'
            self.api(self.issue + '/labels/needs-human', 'DELETE')
            self.path.unlink(missing_ok=True)
        return 'ready', basis

    def run(self, expected=None):
        first = self.evaluate(expected)
        if first[0] != 'ready':
            return first
        second = self.evaluate(self.sha)
        if first != second:
            return second if second[0] != 'ready' else ('wait', 'comparison-changed')
        try:
            result = self.api(self.pull + '/merge', 'PUT', dict(sha=self.sha, merge_method='rebase'))
            if result.get('merged') is True:
                return 'merged', 'rebase'
        except Permanent:
            pr = self.api(self.pull)
            if pr['state'] == 'open' and pr['head']['sha'] == self.sha and pr.get('mergeable') is True:
                return self.hold('merge-denied')
        except (RuntimeError, TimeoutError, ValueError, OSError):
            pass
        observed = self.api(self.pull)
        if observed.get('merged') and observed['head']['sha'] == self.sha:
            return 'merged', 'readback'
        return 'wait', 'unconfirmed'
