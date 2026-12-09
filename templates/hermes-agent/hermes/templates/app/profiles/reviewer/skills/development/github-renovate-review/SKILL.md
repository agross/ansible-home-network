---
name: github-renovate-review
description: Review release impact for pull requests selected by the reviewer webhook when their GitHub head branch starts with renovate/. Includes unfinished review recovery.
---

# GitHub Renovate release review

Use only for an eligible reviewer webhook that selected this skill from the
fetched PR's head branch. Use the file tool to read the [shared review workflow](../github-pr-review/review-workflow.md),
resolving the link from this skill's directory. Follow the workflow in order and
apply the requirements below at the corresponding steps.

1. **Start the round.** Set `issue_number` to JSON `null`. Skip original-issue
   lookup and issue mutations. Dependency dashboard links are tracking only.
2. **Assess release impact.** Identify every changed dependency and its old and
   new versions from the pinned diff. Read upstream release notes, changelogs,
   and migration guides across the upgrade range, including patch releases.
   Inspect the upstream comparison or documentation if a material question
   remains. Match changes to the pinned consumers' APIs, configuration, defaults,
   runtime requirements, and deployment. Check bundled code and configuration
   changes for regressions. For each relevant behavior change, cite the upstream
   source if applicable, the affected repository path or setting, the consequence,
   and a concrete check or mitigation.
3. **Publish the result.** Include actionable findings and specific material
   limits. For a verified clean update, use one sentence naming the dependency
   and range and stating that no relevant behavior or breaking changes were
   found. Link upstream evidence when available. Keep routine checks, availability
   probes, comparison details, and rollout inventories in the assessment record.
   Omit issue status. If a material compatibility question remains unanswered,
   report the blocker instead of publishing a clean verdict. Follow the shared
   workflow through final readback or a specific blocker.
