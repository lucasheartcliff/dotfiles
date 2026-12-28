#!/usr/bin/env bash

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1" >&2
}

usage() {
    cat <<'USAGE'
Usage: scripts/install-ai-skills.sh

Installs third-party agent skills globally, pinned to reviewed commits:
  - mattpocock/skills                Codex only (Claude Code uses the plugin)
  - cloudflare/security-audit-skill  Claude Code and Codex
  - pbakaus/impeccable               Claude Code and Codex, usage data off

Safe to run again: it reinstalls the same pinned versions.

Options:
  -h, --help   Show this help message.
USAGE
}

# Skills are instructions that agents obey, so upstream changes must be
# reviewed before these commits are bumped.
MATT_POCOCK_SOURCE="mattpocock/skills#558baad362af1352fb24c7998d758ba15ed8d581"
SECURITY_AUDIT_SOURCE="cloudflare/security-audit-skill#ff8913ca900023b4b50b7d0db54fb9c321d7d29f"
IMPECCABLE_SOURCE="pbakaus/impeccable#5b8a57f563a217cdae9328ffe7adaae972be7b5c"

# grill-me and grill-with-docs call grilling and domain-modeling; tdd and
# improve-codebase-architecture call codebase-design.
MATT_POCOCK_SKILLS=(
    grill-me
    grill-with-docs
    grilling
    domain-modeling
    codebase-design
    tdd
    code-review
    diagnosing-bugs
    improve-codebase-architecture
)

# install_skills <source> <comma-separated agents> <skill>...
install_skills() {
    local source="$1"
    local agents_csv="$2"
    shift 2

    local agents
    IFS=',' read -ra agents <<<"$agents_csv"

    log_info "Installing from $source for ${agents[*]}: $*"
    npx -y skills@1.12.2 add "$source" \
        --global --yes --agent "${agents[@]}" --skill "$@"
}

case "${1:-}" in
    "") ;;
    -h|--help)
        usage
        exit 0
        ;;
    *)
        log_error "Unknown option: $1"
        usage >&2
        exit 1
        ;;
esac

if ! command -v npx >/dev/null 2>&1; then
    log_error "npx is required. Run Home Manager first so Node.js/npm is available."
    exit 1
fi

export DISABLE_TELEMETRY=1

install_skills "$MATT_POCOCK_SOURCE" codex "${MATT_POCOCK_SKILLS[@]}"
install_skills "$SECURITY_AUDIT_SOURCE" claude-code,codex security-audit
install_skills "$IMPECCABLE_SOURCE" claude-code,codex impeccable

# The first launcher run also downloads the engine binary, which the launcher
# checks against the SHA-256 list pinned with the skill.
log_info "Turning off Impeccable usage data"
"$HOME/.agents/skills/impeccable/scripts/impeccable" telemetry off

log_info "AI skills setup complete. Restart Claude Code and Codex to load them."
