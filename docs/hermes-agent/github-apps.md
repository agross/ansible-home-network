# Hermes GitHub Apps

The `developer`, `reviewer` and `merger` profiles use separate GitHub App identities.
Each app can be installed on multiple accounts or organizations. See
[the GitHub workflow](github-workflow.md) for handoffs.

## App settings

| Profile | App slug | Webhook URL |
| --- | --- | --- |
| Developer | `agross-developer` | `https://hooks.hermes.therightstuff.de/p/developer/webhooks/developer-github` |
| Reviewer | `agross-reviewer` | `https://hooks.hermes.therightstuff.de/p/reviewer/webhooks/reviewer-github` |
| Merger | `agross-merger` | `https://hooks.hermes.therightstuff.de/p/merger/webhooks/merger-github` |

Choose the [webhook subscriptions](#webhook-subscriptions) for each App.
Each profile reads `/opt/data/profiles/<profile>/github-app.pem`. Developer and
reviewer use `/opt/data/profiles/<profile>/workspace` for checkouts.

Set a distinct webhook secret for each app. Add each app's client ID, webhook
secret, and owner-to-installation-ID mapping under
`vault_hermes_profile.<profile>.github`
in the Hermes host vault. Slugs are set in `host_vars/hermes/hermes-agent.yml`;
client IDs, installation IDs, and webhook secrets are supplied through the
vault. The reviewer also uses its own `vault_hermes_profile.reviewer.opencode_go.api_key`.

The local PEM files are sourced from the matching profile directories under
`templates/hermes-agent/hermes/templates/app/profiles/`; the copy task deploys
these files with profile ownership and mode `0600`. Keep private keys and
webhook secrets out of documentation and version control.

Each route accepts only installation IDs in that profile's mapping. This
limits webhook admission, not individual senders or use of the app private
key. GitHub installation scope controls repository access.

## Repository permissions

Set these under **Permissions & events → Repository permissions** for each
GitHub App. Each profile uses separate installations and credentials. Install
only the Apps each repository needs. Installing the merger opts that repository
into automatic merging of eligible Renovate PRs.

| Repository permission | Developer | Reviewer | Merger | Purpose |
| --- | --- | --- | --- | --- |
| Actions | Read-only | Read-only | No access | The developer and reviewer inspect workflow runs and logs. |
| Checks | Read-only | Read-only | Read-only | Inspect check runs and results. |
| Commit statuses | Read-only | Read-only | Read-only | Inspect commit status results. |
| Contents | Read and write | Read-only | Read and write | The developer pushes branches and the merger rebases and merges eligible PRs. |
| Issues | Read and write | Read and write | Read and write | Manage labels, comments and reactions. The developer also assigns PRs to issue authors. |
| Metadata | Read-only | Read-only | Read-only | GitHub grants repository metadata access automatically. |
| Pull requests | Read and write | Read and write | Read and write | The developer updates PRs, the reviewer submits reviews and the merger checks reviews and discussion threads. |
| Workflows | Read and write **if needed** | No access | Read and write **if needed** | Required when the developer pushes or the merger merges changes to `.github/workflows/`. |

The default reviewer needs only Contents read. Renovate reviews create missing
labels on demand. Each published risk assessment replaces earlier risk labels
with exactly one of `risk:low`, `risk:medium` or `risk:high`. Recovery restores
that label and any `security-fix` and `breaking-change` labels from the review. Other reviews leave these labels alone.

The reviewer never merges. Only a separate merger installation can opt in.

### Merger App

The merger sets `HERMES_HOME` to `/opt/data/profiles/merger` and checks the
configured App slug with `hermes-github-app status --repo OWNER/REPO` before
processing a delivery. Every REST and GraphQL request, including the rebase
merge, must use `gh-app --repo OWNER/REPO -- api …`. If authentication or
identity verification fails, stop without falling back to a personal token.

1. Register `agross-merger` separately. Use the same webhook endpoint pattern
   as the reviewer with route `merger-github` and a unique webhook secret.
   Select only opted-in repositories. Enable rebase merging and grant the
   [merger permissions](#repository-permissions) above. Grant no branch
   protection bypass.
2. Enable the [merger subscriptions](#webhook-subscriptions).
3. In `vault_hermes_profile.merger.github` set `webhook.secret`, `app.client_id`,
   `app.installation_ids` keyed by lowercase owner. Store the vault-encrypted
   App key in `templates/hermes-agent/hermes/templates/app/profiles/merger/github-app.pem`.
   The existing profile PEM rule installs it mode 0600 under `/opt/data/profiles/merger/github-app.pem`.
   The route requires the secret, client ID and installation mapping.
   Profiles share the app mount and UID. Other agent shells may read this key.
   A separate profile provides no OS isolation.
4. Check `hermes_profile.merger.renovate_ids` against numeric bot accounts.
   Installation IDs identify the receiving App, not PR authors. Only same-repo
   `renovate/` PRs to the default branch qualify. Every commit needs verified
   attribution to the owner’s bot. Unverified commits require human review.
5. The script rechecks the completed reviewer receipt, discussions and current CI
   before a head-pinned native rebase. Low-risk security fixes qualify. Retain
   any manual `needs-human` veto until a human removes it. Failed CI creates a
   hold tied to its label event in the profile's `decisions/` directory.
   Missing ownership evidence leaves the label in place.

Inspect `/opt/data/profiles/merger/logs/decisions.log` in the container or
`/data/hermes-agent/app/profiles/merger/logs/decisions.log` on the host.
The receiver saves only the installation ID, repository and PR number or CI
SHA in the merger profile's `merge-queue.sqlite3`. HTTP 202 means Hermes
scheduled the script-only `process-merge-queue` job. Check the decision log
for completion. HTTP 200 can mean ignored or failed admission. Investigate
`admission-failed` and redeliver the event after fixing storage.

Ansible provisions the job in post-configuration. Check it with
`hermes --profile merger cron list` in the container. Every five minutes
the same job recovers pending work after overlapping triggers or restarts.
It never scans GitHub for missed events. Duplicate pending targets collapse
into one fresh evaluation. Transient errors get up to three attempts.
Redeliver a relevant event after `exhausted` or a missed webhook.
Disabling the route via its secret also disables queued decisions once the
profile configuration updates. Suspend the App to stop in-flight access.

To roll back, suspend the installation first or disable the route by clearing
its installation mapping. Revoke the key when retiring the App. Keep merging
disabled before reverting the review format.

### Workflow permissions
Actions read is separate from Workflows write;
reading CI runs does not require permission to modify workflow files.

## Webhook subscriptions

In each GitHub App's **Permissions & events → Subscribe to events**, select
only the rows with an action in that profile's column. GitHub sends the event
and Hermes filters its actions. A dash means leave the subscription off.

| GitHub event | Developer | Reviewer | Merger |
| --- | --- | --- | --- |
| Issues (`issues`) | `labeled` with `ready-for-agent` | — | — |
| Issue comment (`issue_comment`) | `created` by a human | — | — |
| Pull request (`pull_request`) | `labeled` with `ready-for-agent` | `opened`, `reopened`, `ready_for_review`, `synchronize`, `edited` for Renovate release notes | `unlabeled` for `in-review` or `needs-human` |
| Pull request review (`pull_request_review`) | `submitted` | — | `submitted`, `dismissed` |
| Pull request review thread (`pull_request_review_thread`) | — | — | `resolved` |
| Check run (`check_run`) | — | — | `completed` |
| Check suite (`check_suite`) | — | — | `completed` |
| Status (`status`) | — | — | All commit status updates, including pending |

### What triggers work

- **Developer** skips issues labeled `interactive-agent`. Issue comments include
  PR conversation comments. For PR comments the script requires an open PR
  with `ready-for-agent`. The developer re-fetches the item and comment, checks
  designation and verifies current write or admin access before acting. The
  script ignores clean and hold assessments from bots on matching Renovate
  heads. A submitted review alone grants no repair authority.
- **Reviewer** fetches the PR and selects release review for `renovate/` heads
  and code review otherwise. Pushing a new head triggers `synchronize`.
  For `edited`, the sender must be a configured Renovate bot and the PR author.
  When the `### Release Notes` section appears or changes, the reviewer can
  update its incomplete hold in place on the same comparison. Whitespace and
  footer edits do not count. To process an edit made before rollout, redeliver
  that `pull_request.edited` event to the reviewer after deployment. A complete
  low-risk merge recommendation without breaking changes or manual work clears
  `needs-human` only if the latest label event identifies the reviewer as its
  owner. Other outcomes retain the hold. Human and merger vetoes remain intact.
  A repeated delivery for the same assessed comparison resumes finalization
  without publishing another review.
- **Merger** runs a script without an agent session. A submitted review can
  arrive before the reviewer finishes. Removing `in-review` triggers another
  check after finalization. Removing `needs-human`, dismissing a review or
  resolving a thread also triggers a fresh decision. CI events select open PRs
  whose current head matches the event SHA. Every decision rechecks GitHub
  state. No event alone authorizes a merge.

### Automatic installation events

GitHub automatically delivers `installation.created` and
`installation_repositories.added`. No subscription checkbox is needed.
Only developer and reviewer admit these actions. Their `github_webhook.py`
entrypoint runs ordered `HANDLERS` before agent dispatch. `None` passes the
payload to the next handler. `__hermes_ignore__: true` ends processing.
Unhandled payloads continue to the route's skill.

The label handler, `github_app_labels.py`, handles installation events using
that profile's App credentials. It ensures these labels exist with the
following colors and descriptions:

| Label | Color | Description |
| --- | --- | --- |
| `implementing` | `29e884` | Agent implementation is in progress. |
| `in-review` | `ededed` | Agent review and any required repairs are in progress. |
| `needs-human` | `bf3c05` | Human input, a decision, or final approval is required. |
| `ready-for-agent` | `aa46ed` | Authorized and ready for the developer agent to work on. |

Provisioning updates both the color and description of existing managed labels.

Initial installations provision the payload's repositories; installations with
access to all repositories enumerate the installation's repositories with
pagination. Later additions provision only `repositories_added`. Removal and
deletion events are ignored. Provisioning is repeatable, leaves unrelated
labels alone, and ends without starting an agent session.

To add another script handler, deploy its module in each relevant profile's
`scripts/` directory and register it in `github_webhook.py`. Extend the route's
`events` and `filters` when admitting additional events; the dispatcher only
sees events that pass those checks.

The owner-to-installation-ID mapping must be configured before deliveries can
be admitted. For a new account, add the installation ID to the appropriate
profile's vault mapping, deploy, then redeliver the installation event from the
GitHub App's recent deliveries. Existing installations can also redeliver an
installation or repository-addition event to provision labels after rollout.
The scripts are managed by Ansible in each profile's `scripts/` directory.

Hermes allows 300 seconds for a route script. A failed or timed-out script is
logged and acknowledged as ignored by Hermes, so GitHub will not automatically
retry it. Inspect the gateway logs and redeliver after resolving the failure;
already provisioned labels can safely be processed again. Large installations
may need repository-addition deliveries in smaller batches to fit this limit.

The apps' own webhooks do not require the repository **Webhooks** permission;
that permission is for managing repository webhooks. Grant additional
permissions only for explicitly needed work, such as editing GitHub Actions
workflow files. Repository rules, branch protection, fork access, and
assignability still apply even when the app has these permissions. If an
installation already exists, its owner may need to approve permission changes.

Sources: [GitHub App permissions](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps),
[choosing permissions](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app),
and [webhook events](https://docs.github.com/en/webhooks/webhook-events-and-payloads).

## Container configuration

Compose builds `nousresearch/hermes-agent:v0.22.7-custom` using
`docker/Dockerfile`. The image checks out the pinned plugin revision and copies
`docker/__init__.py` into the plugin directory. It installs the CLI wrappers
from the same checkout in `/opt/github-app`; Hermes installs its plugin
runtime dependencies when the plugin is enabled. Both webhook routes include
the `github_app` toolset.

Enable the bundled `github-app` plugin in Hermes before using its native tools.
The `plugins.enabled` setting selects the plugin but does not by itself prepare
its Python dependencies. On a fresh installation, if Hermes reports the plugin
already enabled but `hermes-github-app` is unavailable, bootstrap the affected
profile on the `hermes` host:

```sh
hermes --profile developer plugins disable github-app
hermes --profile developer plugins enable github-app
```

Use `reviewer` in place of `developer` for that profile. Restart the gateway
when prompted, then run the profile-aware doctor below. The disable step makes
the next enable a state change: Hermes's enablement transaction then prepares
the dependency environment. Disabling alone does not install dependencies.
An already-enabled plugin skips that transaction, even when dependencies are
missing. Ansible manages profile configuration, so a later deployment restores
the configured enabled state; repeat the bootstrap only when its runtime
dependencies have not been prepared.

The developer uses `openai-codex/gpt-6.3-astra`. The reviewer uses OpenCode Go
`gemini-4-argon`, with `glm-5.3-flash` as fallback. These are template settings,
not proof of a running deployment.

## Verification and cutover

After deploying, run the plugin command through Hermes on the `hermes` host
to select a profile:

```sh
hermes --profile developer hermes-github-app doctor --repo OWNER/REPO
hermes --profile reviewer hermes-github-app doctor --repo OWNER/REPO
```

Run each command for a repository in every installation. Use `status` in
place of `doctor` to check the app identity. Test a signed delivery to each
URL and verify the selected profile, installation filter, and resulting
session. Test the developer-to-reviewer feedback loop before disabling old
repository webhooks; overlapping old and new hooks can start duplicate work.
Existing profile skills are not overwritten by the deployment copy task, so
previously deployed skills need a separate update to receive changes.
