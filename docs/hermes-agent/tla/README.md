# Model-checking the Hermes GitHub workflow

Run the same check as [GitHub Actions](../../../.github/workflows/hermes-tla.yaml)
from the repository root with Bash, Java 17 or newer, curl and shasum installed.

```sh
bash docs/hermes-agent/tla/check.sh
```

Add `--traces` to print the expected counterexamples. The script downloads
TLC from the pinned TLA+ release, verifies its SHA-256 digest and runs in a
temporary directory. The first run must exhaust the state space without an
error. Each subsequent run must violate exactly the named invariant (TLC exit
code 12). An unexpected success also fails CI.

## What the model checks

[Workflow.tla](Workflow.tla) composes the following parts of the
[intended workflow](../github-workflow.md). [Workflow.cfg](Workflow.cfg)
selects safety and progress properties.

- [GitHub](GitHub.tla) starts with one designated issue or an existing trusted
  or untrusted Renovate PR. A human can change `needs-human`, push a second
  head, change the comparison basis once, or rerun CI. One crash can interrupt
  work. The model retains GitHub state and allows redelivery after recovery.
- [Developer](Developer.tla) lets two workers compete for an atomic claim.
  The winner opens one linked PR. Findings allow one repair. A clean review,
  human handoff label and successful current CI allow assignment to the author.
- [Reviewer](Reviewer.tla) accepts repeated head notifications in any order.
  Publication and finalization are separate. A receipt allows recovery without
  reposting. A new basis on the same head updates the review in place.
- [Merger](Merger.tla) checks trusted Renovate provenance, finalized low-risk
  review, CI and holds twice before submitting the pinned SHA. Only a matching
  merger-owned CI hold can clear automatically on recovery. Compare the
  [Python policy](../../../templates/hermes-agent/hermes/templates/app/profiles/merger/scripts/policy.py).

`SingleWork`, `Handoff`, `PinnedMerge` and `Protocol` check uniqueness,
assignment prerequisites, review publication on the current head, hold
ownership and matching evidence at the second evaluation. `Progress` assumes
weak fairness for each agent and CI. Continuously enabled work eventually
runs. Review can finish after a crash, and stable eligibility leads to
assignment or merge. Human intervention and eventual CI success are optional.

## Reading the five expected traces

`NoRepairHandoff` and `NoRecoveredMerge` are deliberately false. They show
that assignment after repair and merge after clearing a CI hold remain
reachable in runs containing a crash.

Three other traces share a prefix. CI succeeds and review finishes. The
merger checks twice. Before the merge request takes effect, one fact changes.

| Conjecture | Intervening action |
| --- | --- |
| `NoLateVeto` | A human applies `needs-human`. |
| `GreenAtMerge` | A CI rerun returns checks to pending. |
| `CurrentBasis` | The base ref or merge base changes while the head stays fixed. |

The modeled server accepts a matching head SHA in all three cases. These
traces expose limits of the client check. Repository rules could reject the
write. If the protocol gains a stronger guarantee, move its conjecture into
`Workflow.cfg` and remove the corresponding expected failure from `check.sh`.

## Bounds and assumptions

Each run models one PR with at most two heads. Findings at the second head
mark the repair bound. This cannot prove termination for arbitrary repair
cycles. Renovate repairs requiring explicit designation are outside the model.
The issue starts authorized and its author is assignable. Claims, receipt
updates, label ownership changes and each eligibility evaluation are atomic.
The model abstracts the queue as replayable notifications and fair agent
steps. It omits network failures, permanent event loss, individual GitHub API
reads, branch protection, and unsuccessful merge responses. `clean` includes
resolved discussions and applicable release evidence. `final` includes the
reviewer's reaction and removal of `in-review`.

TLC checks this abstraction independently of the Python code. Keep the model
and implementation tests aligned when changing the protocol.
