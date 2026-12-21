# Hermes reviewer changes

## MODIFIED Requirements

### Requirement: Assess Renovate releases
The reviewer SHALL read publisher notes or changelogs across every intervening release, including patches, image packaging and bundled projects. It SHALL follow advisories and migration guides, inspect pinned usage and bundled edits, and report only relevant risks. It SHALL rate breakage likelihood separately from security urgency and identify missing evidence without claiming a clean verdict.

The reviewer SHALL reassess incomplete holds when Renovate adds or changes release notes.

#### Scenario: Rebase with unchanged missing release coverage
- **WHEN** the latest authenticated reviewer result is an incomplete release hold and a Renovate force-push changes the head
- **AND** the base ref, normalized release notes, complete dependency diff and affected-file contents remain unchanged
- **THEN** stop silently without another comment or mutations to reviews, labels or reactions
- **AND** retain the hold without treating the old review as approval of the new head
- **AND** reassess when evidence changes or cannot be verified completely

#### Scenario: Runtime incompatibility
- **WHEN** a published package requires a runtime unavailable on a supported host
- **THEN** report the affected deployment and corrective action even if the package resolves

#### Scenario: Unused upstream feature
- **WHEN** upstream removes support for a database absent from all affected deployments
- **THEN** omit that change from findings and do not flag it as breaking

#### Scenario: Missing intermediate notes
- **WHEN** the reviewer cannot establish coverage across the range
- **THEN** identify the gap, recommend holding, request human assessment and avoid inflating the risk solely because evidence is missing

#### Scenario: Release published after the first review
- **WHEN** an open, non-draft Renovate PR receives a bot-authored body edit adding release notes after an incomplete hold
- **THEN** re-fetch the PR, reassess the release range and update the one matching review, its receipt, labels and reaction
- **AND** clear the reviewer's own `needs-human` after a complete low-risk merge recommendation with no breaking change or manual work, before removing `in-review`
- **AND** retain the hold for other outcomes and preserve human, merger or unattributed labels even on replay

#### Scenario: Release notes arrive after a rebase
- **WHEN** a filtered release-notes edit targets the current Renovate head and prior holds cover only older heads
- **THEN** start a new assessment when inspection returns neither a matching result nor an in-place refresh
- **AND** publish the result pinned to the current comparison, preserve older reviews and recover the new result on replay
- **AND** stop silently only when the helper verifies unchanged evidence

#### Scenario: Repeated or irrelevant edit
- **WHEN** the delivery repeats, only formatting or unrelated text changes, another actor edits the PR, or the verdict already has complete evidence
- **THEN** do not reassess or publish a duplicate

#### Scenario: Evidence changes during reassessment
- **WHEN** release notes change between inspection and publication
- **THEN** reject the stale plan and require inspection of the current notes

### Requirement: Hand off review results
The reviewer SHALL retain `in-review` for outstanding corrections and preserve delegation. Without verified developer origin or designation it SHALL add `needs-human` and explain manual delegation for outstanding corrections. For clean code PRs it SHALL remove `in-review` from the PR and identifiable original issue and set `needs-human` on the PR. Clean Renovate reviews SHALL leave human disposition to the merger and preserve existing vetoes.

#### Scenario: Clean PR
- **WHEN** all corrections are verified on an ordinary code PR and evidence supports handoff
- **THEN** publish `clean`, complete the human handoff and leave assignment to the developer

#### Scenario: Finalize a dependency review
- **WHEN** a clean Renovate assessment has been submitted
- **THEN** verify classification labels and the reviewer reaction before removing `in-review` as the final completion signal
- **AND** leave the PR open without adding `needs-human` even when no merger is installed

#### Scenario: Recover interrupted finalization
- **WHEN** publication succeeded but a label or reaction operation failed
- **THEN** restore missing effects from the existing assessment without a duplicate review or premature completion signal

#### Scenario: Outcome reactions
- **WHEN** the assessment and required label updates are verified
- **THEN** replace reviewer eyes with a single thumbs-up for clean or thumbs-down for changes requested, preserving other users’ reactions

## ADDED Requirements

### Requirement: Publish concise deployment guidance
The reviewer SHALL lead with the production risk and one recommendation, explain why with an upstream link when available and group related findings. It SHALL omit version recaps, successful probes, CI inventories and routine verification details. Pending CI alone SHALL NOT change the technical recommendation.

#### Scenario: Urgent compatible security fix
- **WHEN** the only relevant changes fix urgent vulnerabilities without requiring operator action
- **THEN** recommend immediate merge, summarize exposure and advisory identifiers, and leave CI enforcement to the merger

#### Scenario: Routine update or manual preparation
- **WHEN** compatibility is established
- **THEN** recommend normal merge for a routine update or name the prerequisite after which to merge and distinguish pre-deployment steps from PR edits

#### Scenario: Configuration rework
- **WHEN** an option used by the deployment was removed
- **THEN** recommend rework before merge, identify the affected file or setting, minimum correction and verification step, and request changes

### Requirement: Classify and transmit release impact
The reviewer SHALL include a versioned hidden assessment bound to the review basis, covering risk, security fixes, applicable breaking changes, manual work, evidence completeness and recommendation. It SHALL reconcile exactly one of `risk:low`, `risk:medium`, `risk:high` for a rated update plus applicable `security-fix` and `breaking-change` labels, preserving unrelated labels. It SHALL never perform merges.

#### Scenario: Grouped updates
- **WHEN** one dependency fixes a vulnerability and another requires a database migration
- **THEN** apply both finding labels and the highest risk, `risk:high`, replacing stale ratings and creating missing labels with `#ff0000` for `breaking-change`

#### Scenario: Risk scale
- **WHEN** the reviewer assesses used interfaces, defaults and runtime requirements
- **THEN** rate compatible behavior low, a plausible regression requiring targeted validation medium, and likely outage, incompatible configuration or mandatory migration high
