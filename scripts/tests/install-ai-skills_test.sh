#!/usr/bin/env bash

# Runs install-ai-skills.sh against a stub npx, so nothing is downloaded.

set -euo pipefail

SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/install-ai-skills.sh"
WORK_DIR="$(mktemp -d)"
trap 'rm -rf "$WORK_DIR"' EXIT

failures=0

check() {
    local name="$1"
    shift
    if "$@"; then
        echo "ok   - $name"
    else
        echo "FAIL - $name"
        failures=$((failures + 1))
    fi
}

mkdir "$WORK_DIR/bin" "$WORK_DIR/empty"
export NPX_LOG="$WORK_DIR/npx.log"
cat >"$WORK_DIR/bin/npx" <<'STUB'
#!/bin/bash
echo "telemetry_off=${DISABLE_TELEMETRY:-} $*" >>"$NPX_LOG"
exit "${NPX_EXIT:-0}"
STUB
chmod +x "$WORK_DIR/bin/npx"

run() {
    : >"$NPX_LOG"
    status=0
    PATH="$WORK_DIR/bin:$PATH" "$SCRIPT" "$@" >"$WORK_DIR/out" 2>&1 || status=$?
}

run
check "succeeds" test "$status" -eq 0
check "installs from two sources" test "$(wc -l <"$NPX_LOG")" -eq 2
check "pins every source to a full commit" \
    test "$(grep -cE 'add [a-z-]+/[a-z-]+#[0-9a-f]{40} ' "$NPX_LOG")" -eq 2
check "disables telemetry" test "$(grep -c '^telemetry_off=1 ' "$NPX_LOG")" -eq 2
check "installs Matt Pocock skills for Codex only" \
    grep -qE 'mattpocock/skills#.* --agent codex --skill grill-me ' "$NPX_LOG"
check "includes the skills that others call" \
    grep -qE ' grilling domain-modeling codebase-design ' "$NPX_LOG"
check "installs security-audit for both agents" \
    grep -qE 'security-audit-skill#.* --agent claude-code codex --skill security-audit$' "$NPX_LOG"

NPX_EXIT=3 run
check "stops at the first failed install" test "$status" -eq 3 -a "$(wc -l <"$NPX_LOG")" -eq 1

run --help
check "help installs nothing" test "$status" -eq 0 -a ! -s "$NPX_LOG"

run --bogus
check "rejects unknown options" test "$status" -eq 1 -a ! -s "$NPX_LOG"

status=0
PATH="$WORK_DIR/empty" /bin/bash "$SCRIPT" >"$WORK_DIR/out" 2>&1 || status=$?
check "reports missing npx" test "$status" -eq 1
check "names npx in the error" grep -q "npx is required" "$WORK_DIR/out"

if [ "$failures" -gt 0 ]; then
    echo "$failures check(s) failed"
    exit 1
fi
