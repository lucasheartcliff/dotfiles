from pathlib import Path

import yaml

from team_sync.personas import load_personas
from team_sync.render import filter_note_body, render_agent

EXPECTED = Path(__file__).parent / "fixtures" / "expected"


def _persona(vault, name):
    return next(p for p in load_personas(vault) if p.agent_name == name)


def test_filter_drops_paused_history_comments_intro():
    body = (
        "\n> intro\n> segue\n\n## Regras\n- [ ] pausada\n  - [ ] pausada indentada\n"
        "- [x] ativa\n<!-- comentário\nmultilinha -->\ntexto\n\n## Histórico de revisões\n- v1\n"
    )
    assert filter_note_body(body) == "## Regras\n- [x] ativa\ntexto"


def test_filter_keeps_blockquote_that_is_not_the_intro():
    assert filter_note_body("## A\n> citação\n") == "## A\n> citação"


def test_filter_renders_wikilinks_as_text():
    body = "| a | [[Normativas/QA\\|QA]] |\nver [[Design de Telas#Etapas]] e [[Equipe/Frontend]]"
    assert filter_note_body(body) == "| a | QA |\nver Design de Telas e Frontend"


def test_filter_demotes_headings_when_asked():
    assert filter_note_body("# A\n## B\n###### C", demote=1) == "## A\n### B\n###### C"


def test_render_matches_golden(fixture_vault):
    rendered = render_agent(_persona(fixture_vault, "frontend"), fixture_vault)
    assert rendered == (EXPECTED / "frontend.md").read_text(encoding="utf-8")


def test_render_omits_tools_when_none(fixture_vault):
    rendered = render_agent(_persona(fixture_vault, "qa"), fixture_vault)
    assert "\ntools:" not in rendered
    assert "model: opus" in rendered


def test_render_omits_process_section_when_none(fixture_vault):
    persona = _persona(fixture_vault, "qa")
    rendered = render_agent(persona.__class__(**{**persona.__dict__, "processos": []}), fixture_vault)
    assert "# Processos" not in rendered


def test_description_with_colon_is_valid_yaml(fixture_vault):
    rendered = render_agent(_persona(fixture_vault, "frontend"), fixture_vault)
    frontmatter = yaml.safe_load(rendered.split("---\n")[1])
    assert frontmatter == {
        "name": "frontend",
        "description": "Implementa interfaces: Next.js e React.",
        "tools": "Read, Edit, Write",
        "model": "inherit",
    }


def test_render_inlines_note_with_template_placeholders(fixture_vault):
    (fixture_vault / "Normativas/Modelo.md").write_text(
        "---\ndate: {{date}}\n---\n\n## Modelo\n- [x] regra\n", encoding="utf-8"
    )
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace('  - "[[Normativas/QA]]"\n', '  - "[[Normativas/QA]]"\n  - "[[Normativas/Modelo]]"\n'), encoding="utf-8")
    rendered = render_agent(_persona(fixture_vault, "qa"), fixture_vault)
    assert "## Normativas/Modelo\n\n### Modelo\n- [x] regra" in rendered
