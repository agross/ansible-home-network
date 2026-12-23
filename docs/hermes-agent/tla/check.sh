#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cp ./*.tla Workflow.cfg Authorization.cfg "$work/"
cd "$work"

curl --fail --silent --show-error --location --retry 3 --output tla2tools.jar \
  https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar
printf '%s  tla2tools.jar\n' b6cd3c359d6b9f5ee8af6699fb8e0e87606cbbff644954fbe79fd8f4b68da6f7 |
  shasum --algorithm 256 --check

run_tlc() {
  java -XX:+UseParallelGC -Xmx1g -jar tla2tools.jar -workers 1 -config "$1.cfg" "$model"
}

traces=${1:-}
check_model() {
  local model=$1 init=$2 next=$3 property status
  shift 3
  run_tlc "$model"

  # Require the specific counterexample. Syntax errors and other failures must fail CI.
  for property in "$@"; do
    printf 'INIT %s\nNEXT %s\nINVARIANT %s\n' "$init" "$next" "$property" > "$property.cfg"
    status=0
    run_tlc "$property" > "$property.log" 2>&1 || status=$?
    if [[ $status != 12 ]] || ! grep -Fq "Invariant $property is violated." "$property.log"; then
      cat "$property.log"
      echo "Expected a counterexample for $model.$property" >&2
      exit 1
    fi
    echo "Reproduced $model.$property counterexample"
    if [[ $traces == --traces ]]; then
      cat "$property.log"
    fi
  done
}

check_model Workflow Init Next NoRepairHandoff NoRecoveredMerge NoLateVeto GreenAtMerge CurrentBasis
check_model Authorization Start Step NoLabeledSelection NoReassessment GreenAtMerge CurrentBasis CurrentEvidence
