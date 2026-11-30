import pytest

from team_sync.vault import LinkError, VaultIndex, parse_link, read_note


def test_read_note_crlf_bom_equals_lf(fixture_vault):
    note = read_note(fixture_vault, "Normativas/CRLF")
    assert note.relpath == "Normativas/CRLF"
    assert note.frontmatter["title"] == "CRLF"
    assert "\r" not in note.body
    assert note.body.startswith("\n## Seção")


def test_read_note_without_frontmatter(fixture_vault):
    (fixture_vault / "Solta.md").write_text("# Só corpo\n", encoding="utf-8")
    note = read_note(fixture_vault, "Solta")
    assert note.frontmatter == {}
    assert note.body == "# Só corpo\n"


def test_parse_link_variants():
    assert parse_link("[[Normativas/QA|QA]]") == ("Normativas/QA", "QA")
    assert parse_link("[[Normativas/QA\\|QA]]") == ("Normativas/QA", "QA")
    assert parse_link("[[Design de Telas#Etapas]]") == ("Design de Telas", "Design de Telas")
    assert parse_link("[[Equipe/Processos/Design de Telas]]") == (
        "Equipe/Processos/Design de Telas",
        "Design de Telas",
    )


def test_resolve_full_path_and_unique_basename(fixture_vault):
    idx = VaultIndex(fixture_vault)
    assert idx.resolve("Normativas/QA") == "Normativas/QA"
    assert idx.resolve("Design de Telas") == "Equipe/Processos/Design de Telas"


def test_resolve_ambiguous_or_missing_raises(fixture_vault):
    idx = VaultIndex(fixture_vault)
    with pytest.raises(LinkError, match="ambíguo"):
        idx.resolve("QA")
    with pytest.raises(LinkError, match="não encontrado"):
        idx.resolve("Nada")


def test_index_ignores_hidden_and_trash(fixture_vault):
    (fixture_vault / ".trash").mkdir()
    (fixture_vault / ".trash" / "Fantasma.md").write_text("x", encoding="utf-8")
    with pytest.raises(LinkError, match="não encontrado"):
        VaultIndex(fixture_vault).resolve("Fantasma")


def test_read_note_invalid_frontmatter_keeps_body(fixture_vault):
    (fixture_vault / "Normativas/Modelo.md").write_text(
        "---\ntitle: \"{{Área}}\"\ndate: {{date}}\n---\n\n## Corpo\n", encoding="utf-8"
    )
    note = read_note(fixture_vault, "Normativas/Modelo")
    assert note.frontmatter == {}
    assert note.frontmatter_error is not None
    assert note.body == "\n## Corpo\n"
