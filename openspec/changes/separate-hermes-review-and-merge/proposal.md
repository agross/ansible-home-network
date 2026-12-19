# Proposal

## Why

Dependency reviews bury deployment decisions in routine verification details. Giving the reviewer merge credentials would also let the same agent assess and execute its own recommendation.

## What Changes

- Publish concise, deployment-specific recommendations with risk and finding labels and a machine-readable assessment.
- **BREAKING** Clean Renovate reviews stop setting `needs-human` by default. A separate script-only merger App decides whether to rebase-merge, wait or hand off. Installation opts repositories in.
- Allow urgent, low-risk security fixes through the same checks as routine updates. Preserve human vetoes and ordinary code review and repair workflows.
- Replace the local draft's reviewer-side squash and text allowlist before rollout. Keep decision logs in Hermes and use webhooks only.

## Capabilities

### New Capabilities
- `hermes-merger` evaluates trusted Renovate updates and performs guarded rebase merges.

### Modified Capabilities
- `hermes-reviewer` assesses release impact and signals completion after publication and finalization.
- `hermes-developer` distinguishes release assessments from authorized repairs and preserves human vetoes on dependency PRs.

## Impact

Changes affect the Hermes Ansible configuration, profile credentials, webhook subscriptions, Python review helper, skills, operator documentation, Sevro fixtures and tests. Existing developer and reviewer Apps keep separate identities. The merger requires its own installation and write permissions. No automated deployment is included.
