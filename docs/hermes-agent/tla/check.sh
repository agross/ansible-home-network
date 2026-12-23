#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp ./*.tla Workflow.cfg "$work/"
cd "$work"

curl --fail --silent --show-error --location --retry 3 --output tla2tools.jar \
  https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar
printf '%s  tla2tools.jar\n' b6cd3c359d6b9f5ee8af6699fb8e0e87606cbbff644954fbe79fd8f4b68da6f7 |
  shasum --algorithm 256 --check

run_tlc() {
  java -XX:+UseParallelGC -Xmx1g -jar tla2tools.jar -workers 1 -config "$1.cfg" Workflow
}

run_tlc Workflow

# Require the specific counterexample. Syntax errors and other failures must fail CI.
for property in NoRepairHandoff NoRecoveredMerge NoLateVeto GreenAtMerge CurrentBasis; do
  printf 'INIT Init\nNEXT Next\nINVARIANT %s\n' "$property" > "$property.cfg"
  status=0
  run_tlc "$property" > "$property.log" 2>&1 || status=$?
  if [[ $status != 12 ]] || ! grep -Fq "Invariant $property is violated." "$property.log"; then
    cat "$property.log"
    echo "Expected a counterexample for $property" >&2
    exit 1
  fi
  echo "Reproduced $property counterexample"
  if [[ ${1:-} == --traces ]]; then
    cat "$property.log"
  fi
done
