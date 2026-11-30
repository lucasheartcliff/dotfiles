"""Command-line entry point: ``team-sync [--check] [--dry-run]``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .personas import ValidationError
from .sync import OwnershipError, SyncResult, VaultNotFound, sync

DEFAULT_VAULT = "/mnt/c/Users/lucas/Documents/Obsidian"
PREFIX = "team-sync:"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="team-sync", description="Sincroniza a equipe do Obsidian para o Claude Code.")
    parser.add_argument("--check", action="store_true", help="modo do hook: silencioso e nunca falha")
    parser.add_argument("--dry-run", action="store_true", help="mostra o diff sem gravar")
    parser.add_argument("--vault", type=Path, default=Path(os.environ.get("VAULT_PATH", DEFAULT_VAULT)))
    parser.add_argument("--out", type=Path, default=Path.home() / ".claude" / "agents")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run a sync and report it.

    ``--check`` (session hook): runs only when the vault changed, prints one
    line when agents changed, and on any error prints a warning and exits 0
    so the session is never blocked. Manual mode forces a sync, lists what
    changed, and exits 1 on errors.
    """
    args = _parser().parse_args(argv)
    try:
        result = sync(args.vault, args.out, force=not args.check, dry_run=args.dry_run)
    except (ValidationError, OwnershipError, VaultNotFound, OSError) as exc:
        problems = exc.problems if isinstance(exc, ValidationError) else [str(exc)]
        if args.check:
            print(f"{PREFIX} aviso: {problems[0]}" + (f" (+{len(problems) - 1})" if len(problems) > 1 else ""))
            return 0
        print(f"{PREFIX} erro:", *problems, sep="\n  ", file=sys.stderr)
        return 1
    _report(result, check=args.check, dry_run=args.dry_run)
    return 0


def _report(result: SyncResult, *, check: bool, dry_run: bool) -> None:
    if dry_run:
        print(result.diff or f"{PREFIX} nada mudou")
        return
    names = result.written + result.removed
    if check:
        if names:
            print(f"{PREFIX} equipe atualizada: {', '.join(sorted(names))}")
        return
    if not names:
        print(f"{PREFIX} nada mudou")
        return
    parts = []
    if result.written:
        parts.append(f"gravados: {', '.join(result.written)}")
    if result.removed:
        parts.append(f"removidos: {', '.join(result.removed)}")
    print(f"{PREFIX} {'; '.join(parts)}")
