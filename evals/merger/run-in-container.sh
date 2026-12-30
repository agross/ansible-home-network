#!/bin/sh
set -eu
cd /opt/hermes
HERMES_HOME=$(mktemp -d)
export HERMES_HOME
trap "rm -rf -- $HERMES_HOME" EXIT
tar -xf - -C "$HERMES_HOME"
chmod +x "$HERMES_HOME/fake_github.py"
ln -s fake_github.py "$HERMES_HOME/gh-app"
ln -s fake_github.py "$HERMES_HOME/hermes-github-app"
export PATH="$HERMES_HOME:$PATH"
PYTHONPATH=/opt/hermes .venv/bin/python "$HERMES_HOME/check_handoff.py"
