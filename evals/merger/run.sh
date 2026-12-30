#!/bin/sh
# Pipe this archive to a disposable profile in the Hermes app container.
set -eu
base=templates/hermes-agent/hermes
COPYFILE_DISABLE=1 tar -cf - -C "$PWD/evals/merger" check_handoff.py fake_github.py \
  -C "$PWD/$base/ansible/post-config.d" cron-jobs.yml \
  -C "$PWD/$base/templates/app/profiles/merger" scripts/github_webhook.py scripts/policy.py scripts/process_merge_queue.py
