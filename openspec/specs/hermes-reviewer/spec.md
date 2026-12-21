# Hermes reviewer

## Purpose

Independently assess pull requests and publish recoverable findings for the exact comparison reviewed.

## Requirements

### Requirement: Select and pin the review
The reviewer App SHALL re-fetch opened, reopened, ready-for-review and synchronized PRs on admitted installations. Recover existing rounds first. Start only open, non-draft PRs without `needs-human`, regardless of designation. Use the release skill for `renovate/` heads and the code skill otherwise. Mark the PR and verified original issue `in-review` and acknowledge with eyes. Skip issue lookup and edits for Renovate.

#### Scenario: Renovate dashboard link
- **WHEN** a dependency PR references the dashboard and has no designation
- **THEN** review the PR without changing the dashboard or delegating repairs

#### Scenario: Comparison changes
- **WHEN** the head changes during assessment
- **THEN** stop stale writes and leave the new revision to its webhook
- **AND** for a changed merge base or target ref with unchanged head restart at most twice before reporting a blocker
- **AND** retain the assessment if only the target tip advances

### Requirement: Assess code and evidence
The reviewer SHALL inspect the complete pinned diff, affected consumers, applicable tests, checks and review discussions. It SHALL identify actionable regressions with evidence, impact and a concrete correction. It SHALL resolve a thread only after verifying the requested correction, including for outdated and human threads. It SHALL leave implementation, approval, merge and deployment to others.

#### Scenario: Outstanding correction
- **WHEN** tests pass but an open request remains unverified
- **THEN** leave the thread open and withhold a clean verdict without duplicating an existing finding

### Requirement: Assess Renovate releases
The reviewer SHALL check upstream release notes, changelogs and migration guidance across the upgrade range against pinned consumers and bundled changes. It SHALL cite affected behavior and mitigation or identify unresolved evidence before calling an update clean.

#### Scenario: Rebase with unchanged missing release coverage
- **WHEN** the latest authenticated reviewer result is an incomplete release hold and a Renovate force-push changes the head
- **AND** the base ref, normalized release notes, complete dependency diff and affected-file contents remain unchanged
- **THEN** stop silently without another comment or mutations to reviews, labels or reactions
- **AND** retain the hold without treating the old review as approval of the new head
- **AND** reassess when evidence changes or cannot be verified completely

#### Scenario: Runtime incompatibility
- **WHEN** a published package requires a runtime unavailable on a supported host
- **THEN** report the affected deployment and corrective action even if the package resolves

### Requirement: Publish and recover one review
The reviewer SHALL serialize publication, verify the comparison before writes and submit one `COMMENT` review per assessed head, merge base and base ref with the verdict, receipt and inline findings. It SHALL verify the authenticated author's published result, labels, thread changes and reactions. Recovery SHALL resume missing effects without duplicate publication or changing unrelated labels and reactions.

#### Scenario: Publication succeeded but finalization failed
- **WHEN** another delivery finds the matching reviewer result
- **THEN** reconcile only incomplete effects and leave a completed round untouched

#### Scenario: Ambiguous submission
- **WHEN** readback cannot establish that the submitted review was accepted
- **THEN** report the blocker without a blind retry or a success reaction

### Requirement: Hand off review results
The reviewer SHALL retain `in-review` for outstanding corrections and preserve existing delegation. Without verified developer origin or designation it SHALL also apply `needs-human` and explain manual delegation. For clean reviews it SHALL remove `in-review` from the PR and identifiable original issue and set `needs-human` on the PR. It SHALL replace its eyes with thumbs-up for clean or thumbs-down for changes requested after verified finalization.

#### Scenario: Clean PR
- **WHEN** all corrections are verified and the evidence supports handoff
- **THEN** publish `clean`, complete the human handoff and leave assignment to the developer

### Requirement: Isolate scheduled audits
The reviewer SHALL run consistency audits only for configured jobs with the audit skill and matching repository, checkout and preparation evidence. It SHALL create only verified distinct issues, without assignments, labels, delegation, source changes or edits to existing issues.

#### Scenario: Wrong checkout
- **WHEN** the prepared checkout does not match the scheduled repository
- **THEN** stop before creating issues
