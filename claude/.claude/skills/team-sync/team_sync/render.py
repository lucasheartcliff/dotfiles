"""Rendering a persona (plus its norms and processes) as a Claude Code agent file."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from .personas import Persona
from .vault import WIKILINK, parse_link, read_note

GLOBAL_NORM = "Normativas/CLAUDE"
GLOBAL_NORM_LINE = "Regras gerais: as do CLAUDE.md global (já carregadas na sessão)."
HISTORY_HEADING = "## Histórico de revisões"

_PAUSED_RULE = re.compile(r"^\s*- \[ \]")
_COMMENT = re.compile(r"<!--.*?-->\n?", re.DOTALL)
_HEADING = re.compile(r"^(#{1,6}) ", re.MULTILINE)


def marker(source_relpath: str) -> str:
    """Ownership marker written as the first body line of every generated file."""
    return f"<!-- gerado por team-sync a partir de {source_relpath}.md — edite no Obsidian, não aqui -->"


def filter_note_body(body: str, *, demote: int = 0) -> str:
    """Reduce a note body to what an agent should read.

    Drops paused rules (``- [ ]``), the leading intro blockquote, HTML
    comments and the revision-history section; renders wikilinks as their
    display text; optionally demotes headings by ``demote`` levels (capped
    at ``######``). Returns the text without surrounding blank lines.
    """
    text = _COMMENT.sub("", body)
    text = text.split(HISTORY_HEADING, 1)[0]
    lines = _drop_intro_blockquote(text.split("\n"))
    lines = [line for line in lines if not _PAUSED_RULE.match(line)]
    text = WIKILINK.sub(lambda m: parse_link(m.group(1))[1], "\n".join(lines))
    if demote:
        text = _HEADING.sub(lambda m: "#" * min(6, len(m.group(1)) + demote) + " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip("\n")


def _drop_intro_blockquote(lines: list[str]) -> list[str]:
    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    end = start
    while end < len(lines) and lines[end].startswith(">"):
        end += 1
    return lines[end:] if end > start else lines


def render_agent(persona: Persona, vault: Path) -> str:
    """Return the full content of ``~/.claude/agents/<agent_name>.md``.

    Inlines every linked norm and process (filtered, headings demoted one
    level); ``Normativas/CLAUDE`` is replaced by a pointer line because the
    global CLAUDE.md is already loaded in every session.
    """
    sections = [
        _frontmatter(persona),
        marker(persona.source),
        "",
        f"# {persona.title}",
        "",
        filter_note_body(persona.body),
        "",
        "# Normativas",
        *(_inlined(vault, rel) for rel in persona.normativas),
    ]
    if persona.processos:
        sections += ["", "# Processos", *(_inlined(vault, rel) for rel in persona.processos)]
    return "\n".join(sections) + "\n"


def _frontmatter(persona: Persona) -> str:
    data = {"name": persona.agent_name, "description": persona.description}
    if persona.tools is not None:
        data["tools"] = ", ".join(persona.tools)
    data["model"] = persona.model
    dumped = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=10**9)
    return f"---\n{dumped}---"


def _inlined(vault: Path, relpath: str) -> str:
    if relpath == GLOBAL_NORM:
        content = GLOBAL_NORM_LINE
    else:
        content = filter_note_body(read_note(vault, relpath).body, demote=1)
    return f"\n## {relpath}\n\n{content}"
