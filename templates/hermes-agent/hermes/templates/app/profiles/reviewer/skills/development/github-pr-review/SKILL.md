---
name: github-pr-review
description: Review development pull requests selected by the reviewer webhook when their GitHub head branch does not start with renovate/. Includes unfinished review recovery.
---

# GitHub development PR review

Use only for an eligible reviewer webhook that selected this skill from the
fetched PR's head branch. Follow the [shared review workflow](review-workflow.md)
in order, applying the requirements below at the corresponding steps.

1. **Identify the issue.** Use the original-issue marker on a verified
   developer-origin PR, or an unambiguous linked or closing issue otherwise.
   A dependency-dashboard backlink is operational tracking unless it explicitly
   closes or supplies acceptance criteria for the PR. Fetch a verified original
   issue and use its number in the plan. For an ambiguous, inaccessible, or
   missing link, record the evidence limit and set `issue_number` to JSON `null`.
2. **Assess the change.** Derive requirements from the linked issue's criteria
   and exclusions, authorized current scope, and repository standards. Check
   correctness, regressions, error handling, and security-relevant changes.
3. **Publish the result.** Report scope, acceptance evidence, checks, and
   material limitations. If the original issue remains unidentified after
   checking closing references, state that evidence limit. For a clean
   dependency-pin review, state the pinned consumer, old-value search result,
   availability evidence when obtained, and final check results, including
   any still-running checks. Follow the shared workflow through final readback
   or a specific blocker.
