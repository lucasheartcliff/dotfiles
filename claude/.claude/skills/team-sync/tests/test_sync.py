import json

import pytest

from team_sync.personas import ValidationError
from team_sync.sync import OwnershipError, sync, vault_hash


@pytest.fixture
def out(tmp_path):
    return tmp_path / "agents"


def test_first_sync_writes_agents_and_state(fixture_vault, out):
    result = sync(fixture_vault, out)
    assert result.changed and result.written == ["frontend", "qa"] and result.removed == []
    assert sorted(p.name for p in out.glob("*.md")) == ["frontend.md", "qa.md"]
    state = json.loads((out / ".team-sync-state.json").read_text())
    assert state == {"hash": vault_hash(fixture_vault), "agents": ["frontend", "qa"]}


def test_second_sync_unchanged_is_noop(fixture_vault, out):
    sync(fixture_vault, out)
    before = (out / "qa.md").stat().st_mtime_ns
    result = sync(fixture_vault, out)
    assert not result.changed and result.written == [] and result.removed == []
    assert (out / "qa.md").stat().st_mtime_ns == before


def test_force_rewrites_nothing_when_content_identical(fixture_vault, out):
    sync(fixture_vault, out)
    result = sync(fixture_vault, out, force=True)
    assert result.written == [] and result.removed == []


def test_edit_in_linked_norm_rewrites_only_dependents(fixture_vault, out):
    sync(fixture_vault, out)
    norm = fixture_vault / "Normativas/Frontend.md"
    norm.write_text(norm.read_text(encoding="utf-8").replace("TypeScript", "TS"), encoding="utf-8")
    result = sync(fixture_vault, out)
    assert result.changed and result.written == ["frontend"]
    assert "- [x] TS por padrão." in (out / "frontend.md").read_text(encoding="utf-8")


def test_crlf_change_alone_does_not_change_hash(fixture_vault):
    before = vault_hash(fixture_vault)
    note = fixture_vault / "Normativas/QA.md"
    note.write_bytes(note.read_bytes().replace(b"\n", b"\r\n"))
    assert vault_hash(fixture_vault) == before


def test_handmade_agent_same_name_raises_and_writes_nothing(fixture_vault, out):
    out.mkdir()
    (out / "qa.md").write_text("meu agente feito à mão\n", encoding="utf-8")
    with pytest.raises(OwnershipError, match="qa.md"):
        sync(fixture_vault, out)
    assert (out / "qa.md").read_text(encoding="utf-8") == "meu agente feito à mão\n"
    assert not (out / "frontend.md").exists()
    assert not (out / ".team-sync-state.json").exists()


def test_unrelated_handmade_agent_untouched(fixture_vault, out):
    out.mkdir()
    (out / "meu.md").write_text("manual\n", encoding="utf-8")
    sync(fixture_vault, out)
    persona = fixture_vault / "Equipe/QA.md"
    persona.write_text(persona.read_text(encoding="utf-8").replace("status: ativa", "status: pausada"), encoding="utf-8")
    sync(fixture_vault, out)
    assert (out / "meu.md").read_text(encoding="utf-8") == "manual\n"


def test_renamed_or_paused_persona_removes_old_file(fixture_vault, out):
    sync(fixture_vault, out)
    fe = fixture_vault / "Equipe/Frontend.md"
    fe.write_text(fe.read_text(encoding="utf-8").replace("agent_name: frontend", "agent_name: front"), encoding="utf-8")
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace("status: ativa", "status: pausada"), encoding="utf-8")
    proc = fixture_vault / "Equipe/Processos/Design de Telas.md"
    proc.write_text(proc.read_text(encoding="utf-8").replace('  - "[[Equipe/QA]]"\n', ""), encoding="utf-8")
    result = sync(fixture_vault, out)
    assert result.written == ["front"] and result.removed == ["frontend", "qa"]
    assert sorted(p.name for p in out.glob("*.md")) == ["front.md"]


def test_dry_run_writes_nothing_and_reports_diff(fixture_vault, out):
    result = sync(fixture_vault, out, dry_run=True)
    assert result.written == ["frontend", "qa"]
    assert "+++ frontend.md" in result.diff and "+name: qa" in result.diff
    assert not out.exists()


def test_validation_error_keeps_previous_agents_and_state(fixture_vault, out):
    sync(fixture_vault, out)
    state_before = (out / ".team-sync-state.json").read_text()
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace('description: "Testa tudo."\n', ""), encoding="utf-8")
    with pytest.raises(ValidationError):
        sync(fixture_vault, out)
    assert (out / ".team-sync-state.json").read_text() == state_before
    assert (out / "qa.md").exists()


def test_missing_vault_raises_and_keeps_agents(fixture_vault, out, tmp_path):
    from team_sync.sync import VaultNotFound

    sync(fixture_vault, out)
    with pytest.raises(VaultNotFound):
        sync(tmp_path / "nao-montado", out, force=True)
    assert sorted(p.name for p in out.glob("*.md")) == ["frontend.md", "qa.md"]


def test_user_copy_of_generated_agent_is_never_removed(fixture_vault, out):
    sync(fixture_vault, out)
    copy = out / "my-frontend.md"
    copy.write_text((out / "frontend.md").read_text(encoding="utf-8") + "minha regra\n", encoding="utf-8")
    note = fixture_vault / "Normativas/QA.md"
    note.write_text(note.read_text(encoding="utf-8") + "- [x] nova\n", encoding="utf-8")
    result = sync(fixture_vault, out)
    assert "my-frontend" not in result.removed
    assert copy.read_text(encoding="utf-8").endswith("minha regra\n")


def test_file_quoting_marker_mid_text_is_not_generated(tmp_path):
    from team_sync.sync import is_generated

    f = tmp_path / "x.md"
    f.write_text("---\nname: x\n---\nnota: <!-- gerado por team-sync a partir de y.md -->\n", encoding="utf-8")
    assert not is_generated(f)
