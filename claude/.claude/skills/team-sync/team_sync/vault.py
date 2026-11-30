"""Reading Obsidian notes and resolving wikilinks."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

IGNORED_DIRS = {".obsidian", ".trash", ".git"}
_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
WIKILINK = re.compile(r"\[\[([^\]]+)\]\]")


class LinkError(Exception):
    """A wikilink that points to no note, or to more than one."""


@dataclass(frozen=True)
class Note:
    """A vault note split into frontmatter and body.

    Attributes:
        relpath: POSIX path relative to the vault, without ``.md``.
        frontmatter: Parsed YAML frontmatter (empty when absent).
        body: Text after the frontmatter, with LF line endings.
        frontmatter_error: Why the frontmatter could not be parsed (e.g.
            template placeholders like ``{{date}}``); ``None`` when valid.
    """

    relpath: str
    frontmatter: dict = field(hash=False)
    body: str
    frontmatter_error: str | None = None


def normalize_text(raw: bytes) -> str:
    """Decode note bytes, dropping a UTF-8 BOM and converting CRLF to LF."""
    return raw.decode("utf-8-sig").replace("\r\n", "\n")


def read_note(vault: Path, relpath: str) -> Note:
    """Read ``<vault>/<relpath>.md`` and split its YAML frontmatter.

    Invalid YAML never raises: the body is still returned and the error is
    kept in ``frontmatter_error`` so callers decide whether it matters.

    Raises:
        FileNotFoundError: when the note does not exist.
    """
    text = normalize_text((vault / f"{relpath}.md").read_bytes())
    match = _FRONTMATTER.match(text)
    if not match:
        return Note(relpath, {}, text)
    body = text[match.end():]
    try:
        frontmatter = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        return Note(relpath, {}, body, frontmatter_error=str(exc).splitlines()[0])
    if not isinstance(frontmatter, dict):
        return Note(relpath, {}, body, frontmatter_error="frontmatter não é um mapa")
    return Note(relpath, frontmatter, body)


def parse_link(raw: str) -> tuple[str, str]:
    """Split a wikilink into ``(target, display text)``.

    Accepts the link with or without ``[[ ]]``; handles aliases (``|``),
    table-escaped aliases (``\\|``) and heading anchors (``#``).
    """
    inner = raw.strip()
    if inner.startswith("[[") and inner.endswith("]]"):
        inner = inner[2:-2]
    target, _, alias = inner.replace("\\|", "|").partition("|")
    target = target.split("#", 1)[0].strip()
    display = alias.strip() or target.rsplit("/", 1)[-1]
    return target, display


class VaultIndex:
    """Index of every note in a vault, used to resolve wikilink targets."""

    def __init__(self, vault: Path):
        self.vault = vault
        self._paths: set[str] = set()
        self._by_name: dict[str, list[str]] = {}
        for path in vault.rglob("*.md"):
            rel = path.relative_to(vault)
            if IGNORED_DIRS.intersection(rel.parts):
                continue
            relpath = rel.with_suffix("").as_posix()
            self._paths.add(relpath)
            self._by_name.setdefault(rel.stem, []).append(relpath)

    def resolve(self, link: str) -> str:
        """Return the relpath a wikilink target points to.

        A full path wins; otherwise the basename must be unique.

        Raises:
            LinkError: when the target is missing or ambiguous.
        """
        target, _ = parse_link(link)
        if target in self._paths:
            return target
        matches = self._by_name.get(target.rsplit("/", 1)[-1], [])
        if len(matches) == 1 and "/" not in target:
            return matches[0]
        if len(matches) > 1 and "/" not in target:
            raise LinkError(f"link [[{target}]] ambíguo: {', '.join(sorted(matches))}")
        raise LinkError(f"link [[{target}]] não encontrado")
