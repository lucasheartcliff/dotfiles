"""Generating the global ``~/.claude/CLAUDE.md`` from ``Normativas/CLAUDE.md``."""

from __future__ import annotations

import difflib
import hashlib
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


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _record_path(target: Path) -> Path:
    return target.with_name(f".{target.name}.team-sync.sha256")


def sync_claude_md(vault: Path, target: Path, *, adopt: bool, dry_run: bool = False) -> str | None:
    """Write the generated CLAUDE.md to ``target`` when its content differs.

    The hash of the last written content is recorded next to ``target`` so a
    local edit (e.g. Claude Code's memory shortcut) is detected and never
    silently overwritten.

    Returns ``"CLAUDE.md"`` when written (or would be, with ``dry_run``),
    ``None`` when already up to date.

    Raises:
        OwnershipError: ``target`` is unmanaged (no marker) or was edited
            locally, and ``adopt`` is false. With ``adopt``, it is first
            copied to ``CLAUDE.md.bak-<timestamp>``.
    """
    content = render_claude_md(vault)
    record = _record_path(target)
    if not target.exists():
        current = None
    else:
        current = target.read_text(encoding="utf-8")
    if current == content:
        if not dry_run and _read_record(record) != _sha(content):
            atomic_write(record, _sha(content) + "\n")
        return None
    needs_backup = current is not None and _foreign(target, current, record)
    if needs_backup and not adopt:
        reason = "foi editado localmente; mova a mudança para o Obsidian" if is_generated(target) else "não é gerenciado"
        raise OwnershipError(f"{target} {reason}; rode /team-sync para adotar")
    if dry_run:
        return "CLAUDE.md"
    if needs_backup:
        shutil.copy2(target, target.with_name(f"{target.name}.bak-{datetime.now():%Y%m%d%H%M%S}"))
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(target, content)
    atomic_write(record, _sha(content) + "\n")
    return "CLAUDE.md"


def _read_record(record: Path) -> str | None:
    try:
        return record.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _foreign(target: Path, current: str, record: Path) -> bool:
    """True when ``target`` is not ours to overwrite: no marker, or edited
    since we last wrote it."""
    if not is_generated(target):
        return True
    last = _read_record(record)
    return last is not None and last != _sha(current)
