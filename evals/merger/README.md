# Merger handoff

From the repository root, run against a Hermes app container with SSH access.

```sh
sh evals/merger/run.sh | ssh hermes "docker exec -i -u hermes hermes-agent-app-1 sh -c '$(cat evals/merger/run-in-container.sh)'"
```

This checks admission, job creation and event-triggered execution with the
installed Hermes scheduler in a temporary home. Removing the synthetic
installation before execution must produce an installation rejection.
The worker then processes synthetic Renovate pushes using fake GitHub App
commands. Human edits and `needs-human` must produce zero writes across
pushes. Removing the veto from an otherwise eligible PR must produce exactly
one rebase request pinned to the current commit. The eval checks each logged
decision and excludes HTTP routing. It requires no GitHub credentials.
