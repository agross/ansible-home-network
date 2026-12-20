# Design

## Context

The main specs describe the repository workflow before the local reviewer experiments. The working tree adds risk labels, a visible risk heading and an optional reviewer-side squash operation. These edits are undeployed. The reviewer publishes before updating labels and currently removes `in-review` before reacting. A submitted review alone can therefore race finalization.

## Goals / Non-Goals

Give each role one decision to own. The developer implements authorized work. The reviewer assesses the actual deployment. Only the merger decides whether an eligible Renovate PR can merge. Preserve ordinary PR review, developer repair and scheduled audit behavior. Exclude general code auto-merge, branch rewrites, periodic reconciliation and automatic deployment.

## Decisions

### Run policy in a dedicated Hermes profile

Configure `merger` alongside the existing profiles with its own App, webhook secret, owner installation mapping and private key. Installation on selected repositories opts them in. Remove `renovate-auto-merge.txt` and all reviewer merge calls. Keep the reviewer at Contents read. Grant the merger repository metadata, checks and statuses read, PR and issue access for reviews, comments and labels, Contents write and Workflows write where required. Never grant branch protection bypass.

The route script commits a compact trigger to SQLite before returning a queue receipt. Hermes triggers the profile’s script-only cron job asynchronously. Failed admissions return the ignore sentinel. A five-minute fallback drains saved events only. A nonblocking worker lock prevents concurrent drains. Each delivery replaces the pending target with a fresh row ID so completing an older evaluation cannot erase a new event. Preserve per-PR locks, current-state checks and rotating decision logs. A crash before deletion can replay work.

### Publish one authenticated assessment

Extend the existing reviewer receipt to cover a single hidden record alongside the head and comparison markers. Generate prose and metadata from one validated plan. Example for a compatible security fix:

```html
<!-- hermes-release-assessment {"schema":1,"risk":"low","security":true,"breaking":false,"manual_work":false,"evidence_complete":true,"recommendation":"merge-immediately"} -->
```

Allow `merge-immediately`, `merge-normally`, `merge-after`, `rework` and `hold`. Only the first two permit a merge. Use `null` risk only for an unratable incomplete assessment and never authorize it. A technical recommendation is independent of CI. Check the actual reviewer bot ID resolved from trusted configuration, review commit ID, verdict and comparison. Reject unknown schema, duplicate keys, invalid types, conflicting evidence or missing fields. A receipt correlates publication and recovery. It does not authenticate the author.

The reviewer verifies labels and its outcome reaction before removing `in-review` on a clean Renovate round. Re-fetch the review and completion state on `pull_request_review.submitted` and `pull_request.unlabeled`. Neither event order nor a label alone grants authority. Outstanding corrections retain `in-review` and follow existing repair rules. Incomplete evidence without an actionable correction needs an explicit hold and human handoff, never a fabricated code finding.

### Evaluate fresh state on each event

Route check run and suite completions, commit statuses, review submissions and dismissals, thread resolutions and relevant label removals to the same decision function. Resolve CI events to open PRs by repository and current head. Ignore unrelated, stale or closed work. Paginate reviews, threads, commits, checks and statuses. Use latest attempts per check source and latest status per context. Recheck the comparison, vetoes and CI before the head-pinned GitHub rebase request. Read back merge state after ambiguous responses before considering another attempt.

Map owners to numeric Renovate bot IDs in Ansible (`agross` 224665047, `GROSSWEBER` 225894517). Installation IDs identify the receiving App installation. Validate the author against the owner mapping and establish trusted provenance across the whole commit range. Git author strings alone are insufficient. Where GitHub cannot establish provenance, require human review. Respect a manually applied veto across revisions. Clear a CI hold only with positive evidence the merger applied the current label for CI, correlating its label event with a local record of the reason. Missing or conflicting ownership evidence leaves the hold intact.

## Risks / Trade-offs

- Shared profile storage → separate identities limit routine privileges but do not guarantee isolation from other shells. Keep secrets out of logs and test effective file access.
- GitHub can acknowledge missed processing through HTTP 200 → retain diagnostic logs and leave leftover PRs visible. Recovery covers only events saved locally.
- Branches can lag behind main → accept the agreed integration risk when the comparison remains valid and GitHub can rebase. GitHub generates new commit IDs. Never fall back to squash.
- State can change between the last read and merge → pin the head, serialize local writes and retain GitHub protections. The API cannot atomically pin labels or the base tip.

## Migration Plan

First replace the draft reviewer merge logic and update the developer and reviewer together. Validate the new handoff without merger credentials. Then provision the separate App and enable selected installations after fixture tests. No historical scan. Legacy reviews cannot authorize a merge. To roll back, suspend the merger installation or clear its webhook secret and apply both configurations. Leave outstanding PRs for humans and restore the earlier review contract only with merging disabled.
