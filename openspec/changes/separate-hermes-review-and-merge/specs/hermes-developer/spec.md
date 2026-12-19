# Hermes developer changes

## MODIFIED Requirements

### Requirement: Repair an existing PR
The developer SHALL distinguish actionable maintainer requests and verified reviewer corrections from informational feedback. For authorized repairs it SHALL read the current discussion and open threads, clear the ordinary human handoff before editing, retain designation and verify changes against the existing PR head. It SHALL preserve a human veto on Renovate PRs and unrelated work and never force-push, replace the PR or merge it.

#### Scenario: Reviewer requests a correction
- **WHEN** the configured reviewer reports an in-scope defect on a developer-origin PR
- **THEN** repair and test it, push to the existing head repository and branch, and leave the new revision for independent review

#### Scenario: Unsafe or ambiguous repair
- **WHEN** the head repository is inaccessible or authorized instructions conflict
- **THEN** report the blocker without substituting a base-repository branch or guessing the requested scope

#### Scenario: Release assessment reaches the developer webhook
- **WHEN** the reviewer recommends merging a Renovate PR or identifies operator-only work
- **THEN** do not treat the assessment as repair authorization, assign a dashboard author, or change merger labels

#### Scenario: Explicitly delegated dependency correction
- **WHEN** a designated Renovate PR has an authorized concrete correction and a human veto
- **THEN** preserve the veto during repair and leave the updated head for review and human disposition
