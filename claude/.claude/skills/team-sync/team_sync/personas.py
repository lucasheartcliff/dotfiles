"""Loading and validating persona notes (``Equipe/*.md``) and their processes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .vault import LinkError, Note, VaultIndex, read_note

TEAM_DIR = "Equipe"
PROCESS_DIR = "Equipe/Processos"
SKIPPED = {"README", "_template"}
REQUIRED = ("title", "agent_name", "description", "normativas")
MODELS = {"inherit", "sonnet", "opus", "haiku"}
STATUSES = {"ativa", "pausada"}
AGENT_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class ValidationError(Exception):
    """Raised when the vault has problems; ``problems`` lists all of them."""

    def __init__(self, problems: list[str]):
        super().__init__("\n".join(problems))
        self.problems = problems


@dataclass(frozen=True)
class Persona:
    """An active persona, with every link resolved to a vault relpath."""

    source: str
    title: str
    agent_name: str
    description: str
    model: str
    tools: list[str] | None
    normativas: list[str]
    processos: list[str]
    body: str


def load_personas(vault: Path) -> list[Persona]:
    """Load every active persona in ``<vault>/Equipe`` and validate the set.

    Returns personas sorted by source path.

    Raises:
        ValidationError: with every problem found (fields, names, links,
            process reciprocity).
    """
    index = VaultIndex(vault)
    problems: list[str] = []
    personas = [
        persona
        for note in _persona_notes(vault, problems)
        if (persona := _to_persona(note, index, problems)) is not None
    ]
    _check_unique_names(personas, problems)
    _check_process_reciprocity(vault, index, personas, problems)
    if problems:
        raise ValidationError(problems)
    return personas


def _persona_notes(vault: Path, problems: list[str]) -> list[Note]:
    notes = []
    for path in sorted((vault / TEAM_DIR).glob("*.md")):
        if path.stem in SKIPPED:
            continue
        note = read_note(vault, f"{TEAM_DIR}/{path.stem}")
        if note.frontmatter_error:
            problems.append(f"{note.relpath}: frontmatter inválido ({note.frontmatter_error})")
        elif note.frontmatter.get("type") == "persona":
            notes.append(note)
    return notes


def _to_persona(note: Note, index: VaultIndex, problems: list[str]) -> Persona | None:
    fm, src = note.frontmatter, note.relpath
    status = fm.get("status", "ativa")
    if status not in STATUSES:
        problems.append(f"{src}: status '{status}' inválido (use {', '.join(sorted(STATUSES))})")
    if status == "pausada":
        return None
    missing = [key for key in REQUIRED if not fm.get(key)]
    problems.extend(f"{src}: campo obrigatório '{key}' ausente" for key in missing)
    name = fm.get("agent_name")
    if name and not AGENT_NAME.match(str(name)):
        problems.append(f"{src}: agent_name '{name}' inválido (use kebab-case)")
    model = fm.get("model", "inherit")
    if model not in MODELS:
        problems.append(f"{src}: model '{model}' inválido (use {', '.join(sorted(MODELS))})")
    tools = _as_list(src, "tools", fm.get("tools"), problems, split_commas=True)
    normativas = _resolve_all(src, _as_list(src, "normativas", fm.get("normativas"), problems), index, problems)
    processos = _resolve_all(src, _as_list(src, "processos", fm.get("processos"), problems), index, problems)
    if missing or status not in STATUSES or tools is None:
        return None
    return Persona(
        source=src,
        title=str(fm["title"]),
        agent_name=str(name),
        description=str(fm["description"]),
        model=str(model),
        tools=tools or None,
        normativas=normativas,
        processos=processos,
        body=note.body,
    )


def _as_list(src: str, key: str, value, problems: list[str], *, split_commas: bool = False) -> list[str] | None:
    """Normalize a frontmatter list field; a plain string is one item (or
    comma-separated items when ``split_commas``). Returns ``None`` and records
    a problem for any other type."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()] if split_commas else [value]
    problems.append(f"{src}: '{key}' deve ser lista ou texto")
    return None


def _resolve_all(src: str, links: list | None, index: VaultIndex, problems: list[str]) -> list[str]:
    resolved = []
    for link in links or []:
        try:
            resolved.append(index.resolve(str(link)))
        except LinkError as exc:
            problems.append(f"{src}: {exc}")
    return resolved


def _check_unique_names(personas: list[Persona], problems: list[str]) -> None:
    seen: dict[str, str] = {}
    for persona in personas:
        if persona.agent_name in seen:
            problems.append(
                f"agent_name '{persona.agent_name}' repetido em {seen[persona.agent_name]} e {persona.source}"
            )
        seen.setdefault(persona.agent_name, persona.source)


def _check_process_reciprocity(
    vault: Path, index: VaultIndex, personas: list[Persona], problems: list[str]
) -> None:
    active = {p.source: p for p in personas}
    process_agents: dict[str, set[str]] = {}
    for path in sorted((vault / PROCESS_DIR).glob("*.md")):
        relpath = f"{PROCESS_DIR}/{path.stem}"
        agents = _as_list(relpath, "agentes", read_note(vault, relpath).frontmatter.get("agentes"), problems)
        process_agents[relpath] = set(_resolve_all(relpath, agents, index, problems))
    for persona in personas:
        for process in persona.processos:
            if persona.source not in process_agents.get(process, set()):
                problems.append(
                    f"{persona.source} lista {process}, mas o processo não lista {persona.source} em 'agentes'"
                )
    for process, agents in process_agents.items():
        for agent in sorted(agents):
            if agent in active and process not in active[agent].processos:
                problems.append(
                    f"{process} lista {agent} em 'agentes', mas a persona não lista o processo"
                )
