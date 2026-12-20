# Hermes merger

## Purpose

Decide deterministically when a reviewed Renovate update may merge and when it needs a human.

## ADDED Requirements

### Requirement: Limit authority to trusted dependency updates
The merger SHALL use its own GitHub App installation as repository opt-in. It SHALL restrict merges to open, non-draft, same-repository `renovate/` PRs targeting the default branch. The PR author and every commit must be attributable to the configured Renovate bot for that owner. Missing or conflicting attribution SHALL prevent merging.

#### Scenario: Another owner’s bot or an additional human commit
- **WHEN** a dependency PR has an unexpected author, an unknown owner mapping or a commit outside trusted automation
- **THEN** require human involvement even if the review recommends merging

#### Scenario: Ordinary PR
- **WHEN** a code PR receives a review or CI event
- **THEN** leave the developer and reviewer workflow untouched

### Requirement: Verify completed assessment
The merger SHALL re-fetch the PR and require one valid clean assessment from the trusted reviewer for the current head, merge base and base ref. It SHALL wait for reviewer finalization, reject unresolved threads and outstanding change requests, and never infer approval from editable labels or prose.

#### Scenario: Review arrives before completion
- **WHEN** a submitted review arrives while `in-review` remains
- **THEN** wait for finalization and reassess on its removal

#### Scenario: Stale or ambiguous evidence
- **WHEN** the comparison changed or assessment data is malformed, missing, duplicated or unsupported
- **THEN** never reuse a stale approval or merge without a valid assessment

### Requirement: Apply release policy
The merger SHALL require low production risk, complete evidence, an explicit immediate or routine merge recommendation, no applicable breaking change, no manual work and no unresolved corrections. It SHALL apply the same rules to security fixes and GitHub Actions updates.

#### Scenario: Eligible security fix
- **WHEN** an applicable security fix satisfies the release policy and all independent gates
- **THEN** merge without waiting for human approval or posting a routine comment

#### Scenario: Manual intervention
- **WHEN** a finalized review reports medium or high risk, incomplete evidence, required validation, rework or migration
- **THEN** set `needs-human` without duplicating the review explanation

### Requirement: Evaluate current CI independently
The merger SHALL require at least one successful result and all current checks and commit statuses for the assessed head to be successful, skipped or neutral. Skipped and neutral results alone SHALL NOT count as success. It SHALL wait for pending checks and block failed or cancelled checks even without branch protection.

#### Scenario: Successful rerun
- **WHEN** a check fails or is cancelled
- **THEN** apply `needs-human` immediately
- **AND** after successful reruns clear only a verified merger-owned CI hold if no other blocker remains and reassess the same revision

#### Scenario: No positive evidence
- **WHEN** CI is absent or every result is neutral or skipped
- **THEN** withhold merge and require human involvement if no checks are pending

### Requirement: Respect human control
The merger SHALL preserve human-applied `needs-human` and treat uncertain ownership as a veto. Removing the label SHALL trigger fresh evaluation of every gate.

#### Scenario: Veto survives CI
- **WHEN** a human reapplies the label after a failed check and CI later succeeds
- **THEN** leave the PR open until the human veto is removed

### Requirement: Rebase the reviewed revision only
The merger SHALL use GitHub native rebase merge pinned to the reviewed head, with no alternate merge method. It SHALL allow a conflict-free branch behind the target if the review basis remains valid. It SHALL leave conflicts for Renovate without requesting human help solely for a conflict.

#### Scenario: Main advances
- **WHEN** only the base tip changes and GitHub can rebase the reviewed head
- **THEN** proceed when all other gates pass without requiring a branch refresh

#### Scenario: Head changes during merge
- **WHEN** GitHub rejects the expected head because the PR changed
- **THEN** stop and require assessment of the new head

### Requirement: React only to events
The merger SHALL run without an LLM or periodic reconciliation. It SHALL re-evaluate on relevant reviews, completed handoffs, CI changes, thread resolutions, dismissals and veto removals. Each decision SHALL be logged in Hermes with repository, PR number, assessed SHA when available, outcome and reason. Repeated deliveries SHALL avoid duplicate effects.

#### Scenario: Permanent failure
- **WHEN** permissions or repository policy prevent a permitted merge
- **THEN** request human attention and explain a previously unreported blocker once where write access permits

### Requirement: Acknowledge before evaluating
The receiver SHALL durably save only the installation, repository and PR number or CI SHA before allowing Hermes to trigger a local script-only cron job asynchronously. Admission SHALL make no GitHub calls. Invalid events and failed writes SHALL stop dispatch.

#### Scenario: Slow GitHub
- **WHEN** a signed review or CI delivery arrives
- **THEN** Hermes can return 202 before the worker contacts GitHub, without starting an agent

#### Scenario: Interrupted or overlapping workers
- **WHEN** a trigger is lost, overlaps another run or stops before recording completion
- **THEN** a periodic run recovers pending events, checks current installation and PR state and avoids duplicate effects without scanning repositories

#### Scenario: Transient API failures
- **WHEN** a worker encounters a transient error
- **THEN** retry the saved event on a later run up to three total attempts, log exhaustion and allow manual redelivery
