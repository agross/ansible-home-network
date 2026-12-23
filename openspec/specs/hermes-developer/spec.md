# Hermes developer

## Purpose

Turn authorized GitHub issues and feedback into tested pull requests and hand them to a human after independent review.

## Requirements

### Requirement: Authorize work from current GitHub state
The developer SHALL use its own GitHub App on configured installations. It SHALL re-fetch the target and triggering feedback before acting. An issue requires `ready-for-agent`. PR work requires that label or both the developer origin marker and verified creation by the configured developer bot. Human requests require current write or admin access and must respect stricter project rules.

#### Scenario: Maintainer resumes a designated issue
- **WHEN** a new human comment matches its sender and the author still has write access on a designated issue
- **THEN** acknowledge the comment and resume the requested work without requiring a label toggle

#### Scenario: Copied marker or stale designation
- **WHEN** a human-created PR copies the origin marker but lacks designation, or the issue lost its designation
- **THEN** leave the checkout, labels and reactions unchanged

### Requirement: Handle designated issues and report blockers
The developer SHALL accept designated reviewer-filed issues of any kind under the same rules as other issues. If authorized issue work needs human input or cannot continue, the developer SHALL comment on the issue with the question or blocker and the action needed to resume.

#### Scenario: Maintainer designates a reviewer-reported bug
- **WHEN** an authorized human applies `ready-for-agent` to a reviewer-filed bug whose expected behavior and scope are clear from the evidence
- **THEN** the developer tests and fixes the bug without requiring separate acceptance and exclusion headings

#### Scenario: Issue needs clarification before checkout
- **WHEN** the report and repository evidence leave two plausible expected outcomes
- **THEN** the developer asks which outcome is intended in a verified issue comment and retains `ready-for-agent`

#### Scenario: Implementation cannot continue
- **WHEN** the developer cannot push the implementation branch because the App lacks write access but can still comment
- **THEN** the developer posts and verifies an issue comment explaining the failed push and the access needed to resume

### Requirement: Publish verified implementation
The developer SHALL mark active implementation `implementing`, test behavior changes first, map acceptance criteria to evidence, and publish an issue-linked PR identifying its origin. It SHALL verify the remote branch and open PR match the tested commit and require passing required checks on that head before reporting completion. The reviewer owns `in-review`.

#### Scenario: New implementation
- **WHEN** the developer publishes a tested fix
- **THEN** report the failing and passing test evidence where applicable, acceptance coverage, commit and check results without marking the PR reviewed

#### Scenario: Stale checks
- **WHEN** checks passed only on a previous commit or required results are missing
- **THEN** withhold completion and identify the missing verification

### Requirement: Repair an existing PR
The developer SHALL distinguish actionable maintainer requests and verified reviewer corrections from informational feedback. For authorized repairs it SHALL read the current discussion and open threads, clear the human handoff before editing, retain designation, and verify changes against the existing PR head. It SHALL preserve unrelated work and never force-push, replace the PR or merge it.

#### Scenario: Reviewer requests a correction
- **WHEN** the configured reviewer reports an in-scope defect on a developer-origin PR
- **THEN** repair and test it, push to the existing head repository and branch, and leave the new revision for independent review

#### Scenario: Unsafe or ambiguous repair
- **WHEN** the head repository is inaccessible or authorized instructions conflict
- **THEN** report the blocker without substituting a base-repository branch or guessing the requested scope

### Requirement: Complete human handoff
The developer SHALL verify a clean current-head reviewer result and required CI before assigning an eligible PR to the original issue author. It SHALL verify assignment and report an incomplete handoff if identification or assignment fails.

#### Scenario: Clean review with missing issue author
- **WHEN** the clean PR cannot be assigned to its original issue author
- **THEN** retain `needs-human` and report why assignment could not finish
