# Tasks

## 1. Publish deployment assessments

- [x] 1.1 Replace the draft merge flag with the versioned assessment in the reviewer helper and reference. Test receipt recovery, invalid fields, stale revisions and single publication.
- [x] 1.2 Update the Renovate skill and Sevro grader. Run scenarios for a compatible security fix, unused upstream feature, migration, configuration rework and incomplete evidence. Check concise recommendations, source links and exact labels.
- [x] 1.3 Remove reviewer merge calls, text allowlist and write-permission guidance from the helper, persona, workflow and App documentation. Assert no reviewer request attempts a merge.
- [x] 1.4 Finalize risk and finding labels and reactions before removing `in-review`. Test interruptions between writes, missing merger installation, human veto preservation and ordinary code handoff in reviewer fixtures.

## 2. Preserve developer boundaries

- [x] 2.1 Update developer feedback handling and workflow documentation. Verify through Sevro that release guidance alone triggers no edits, assignment or label changes.
- [x] 2.2 Cover designated dependency repairs with a human veto and ordinary developer-origin repair and assignment in synthetic tests. Verify only the ordinary handoff clears automatically.

## 3. Configure the merger profile

- [x] 3.1 Add Ansible profile configuration, separate vault references, owner bot IDs, key handling and script-only route. Render with synthetic secrets and verify profile selection, installation filtering and absence of LLM dispatch on success, error and timeout.
- [x] 3.2 Document App installation, event subscriptions, permissions, shared mount limitations, log paths and rollback. Compare the rendered route and permission checklist to the documented setup.
- [x] 3.3 Add structured profile-local logging, per-PR serialization and duplicate handling. Replay concurrent synthetic deliveries and verify one effect, no secret output and no scheduled reconciliation.

## 4. Enforce merge policy

- [x] 4.1 Verify PR scope, author, all commits and reviewer identity against fresh GitHub responses. Test both configured owners, mixed commits, forks, copied markers and unknown provenance.
- [x] 4.2 Validate assessment, comparison, completion, threads and release policy. Exercise malformed records, early submission, dismissal, resolution, stale heads and eligible low-risk security and workflow updates.
- [x] 4.3 Re-evaluate current checks and statuses on webhook events. Test pending, absent, skipped-only, cancelled, failed and successful reruns, including pagination and delayed events.
- [x] 4.4 Record CI handoff ownership and respect vetoes. Test human removal, reapplication, lost local evidence and a second independent blocker. Verify explanatory comments are deduplicated.
- [x] 4.5 Recheck all gates before native head-pinned rebase. Test lagging branches, conflicts, permission errors, transient failures and ambiguous responses. Verify no alternative merge method or forced branch update.

## 5. Verify the complete workflow

- [x] 5.1 Replay reviewer output through developer and merger fixtures in both review-first and CI-first order. Verify one eligible merge, no unintended repair and preserved human handoffs.
- [x] 5.2 Run `python3 -m unittest discover --start-directory tests`, both profile fixture suites, affected Sevro cases and `openspec validate --all --strict`. Record results and separate synthetic coverage from any live checks.
- [x] 5.3 Exercise late Renovate notes in the reviewer fixture, filter edits and refresh incomplete holds in place. Verify replay, stale plans and veto preservation.

## Verification

- `python3 -m unittest discover --start-directory tests` passed 64 tests using the Ansible Python environment.
- `python3 -m unittest discover --start-directory evals/developer` passed 32 tests.
- `python3 -m unittest discover --start-directory evals/reviewer` passed 26 tests.
- `openspec validate --all --strict` passed all three items.
- Sevro passed one model trial per synthetic case after reruns. Reviewer coverage included `renovate_security`, `renovate_unused`, `renovate_config`, `renovate_gap` and `renovate_security_and_migration`. Developer coverage included `renovate_guidance`, `renovate_repair` and `developer_origin_repair_resumes_after_human_handoff`.
- The merger tests used synthetic App identities, signed-commit metadata, event deliveries and API responses. No live installation, deployment, review or merge was performed. Verify key access and real commit attribution during rollout.
