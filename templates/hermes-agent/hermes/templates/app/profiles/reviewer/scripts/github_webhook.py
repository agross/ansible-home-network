"""Dispatch GitHub webhooks to scripts, falling through to the route's skill."""

import json
from pathlib import Path
import subprocess
import sys

from github_app_labels import provision


def filter_release_edit(payload):
    if payload.get('action') != 'edited':
        return None
    # Use the same normalization as the publication guard.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/development/github-pr-review/scripts'))
    from review_round import notes_digest
    pr = payload.get('pull_request') or {}
    author = pr.get('user') or {}
    change = (payload.get('changes') or {}).get('body') or {}
    notes = notes_digest(pr.get('body'))
    if (pr.get('state') != 'open' or pr.get('draft') is not False
            or not (pr.get('head') or {}).get('ref', '').startswith('renovate/')
            or author.get('type') != 'Bot' or not author.get('id')
            or author['id'] != (payload.get('sender') or {}).get('id')
            or 'from' not in change or not notes or notes == notes_digest(change['from'])):
        return {'__hermes_ignore__': True}
    return None


# Handlers return None when unhandled, or a Hermes payload when handled.
HANDLERS = (provision, filter_release_edit)


def dispatch(payload):
    for handler in HANDLERS:
        result = handler(payload)
        if result is not None:
            return result
    return payload


def main():
    try:
        print(json.dumps(dispatch(json.load(sys.stdin))))
    except (KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"GitHub webhook handler failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
