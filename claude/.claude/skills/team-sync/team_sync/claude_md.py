"""Generating the global ``~/.claude/CLAUDE.md`` from ``Normativas/CLAUDE.md``."""

from __future__ import annotations

import difflib
import shutil
from datetime import datetime
from pathlib import Path

from .render import filter_note_body, marker
from .sync import OwnershipError, atomic_write, is_generated
from .vault import read_note

SOURCE = "Normativas/CLAUDE"
MARKER = marker(SOURCE)


def render_claude_md(vault: Path) -> str:
    """Return the global CLAUDE.md content: marker + filtered source note."""
    return f"{MARKER}\n\n{filter_note_body(read_note(vault, SOURCE).body)}\n"


def claude_md_diff(vault: Path, target: Path) -> str:
    """Unified diff between ``target`` and what would be generated."""
    old = target.read_text(encoding="utf-8").splitlines(keepends=True) if target.exists() else []
    new = render_claude_md(vault).splitlines(keepends=True)
    return "".join(difflib.unified_diff(old, new, "CLAUDE.md", "CLAUDE.md"))


def sync_claude_md(vault: Path, target: Path, *, adopt: bool, dry_run: bool = False) -> str | None:
    """Write the generated CLAUDE.md to ``target`` when its content differs.

    Returns ``"CLAUDE.md"`` when written (or would be, with ``dry_run``),
    ``None`` when already up to date.

    Raises:
        OwnershipError: ``target`` exists without the marker and ``adopt``
            is false. With ``adopt``, it is first copied to
            ``CLAUDE.md.bak-<timestamp>``.
    """
    content = render_claude_md(vault)
    current = target.read_text(encoding="utf-8") if target.exists() else None
    if current == content:
        return None
    if current is not None and not is_generated(target) and not adopt:
        raise OwnershipError(f"{target} não é gerenciado; rode /team-sync para adotar")
    if dry_run:
        return "CLAUDE.md"
    if current is not None and not is_generated(target):
        shutil.copy2(target, target.with_name(f"{target.name}.bak-{datetime.now():%Y%m%d%H%M%S}"))
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(target, content)
    return "CLAUDE.md"
