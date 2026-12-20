#!/bin/sh
set -eu
cd /opt/hermes
HERMES_HOME=$(mktemp -d)
export HERMES_HOME
trap "rm -rf -- $HERMES_HOME" EXIT
tar -xf - -C "$HERMES_HOME"
PYTHONPATH=/opt/hermes .venv/bin/python "$HERMES_HOME/check_handoff.py"
