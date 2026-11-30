import pytest

from team_sync.cli import main


@pytest.fixture
def args(fixture_vault, tmp_path):
    out = tmp_path / "agents"
    claude_md = tmp_path / "CLAUDE.md"
    return ["--vault", str(fixture_vault), "--out", str(out), "--claude-md", str(claude_md)], out


def test_check_silent_when_unchanged(args, capsys):
    base, _ = args
    assert main(base + ["--check"]) == 0
    capsys.readouterr()
    assert main(base + ["--check"]) == 0
    assert capsys.readouterr().out == ""


def test_check_reports_updated_names(args, capsys):
    base, _ = args
    assert main(base + ["--check"]) == 0
    assert capsys.readouterr().out == "team-sync: equipe atualizada: CLAUDE.md, frontend, qa\n"


def test_check_missing_vault_warns_exit_0(tmp_path, capsys):
    out = tmp_path / "agents"
    out.mkdir()
    (out / "x.md").write_text("manual\n", encoding="utf-8")
    assert main(["--vault", str(tmp_path / "nada"), "--out", str(out), "--claude-md", str(tmp_path / "C.md"), "--check"]) == 0
    printed = capsys.readouterr().out
    assert printed.startswith("team-sync: aviso: vault não encontrado")
    assert [p.name for p in out.iterdir()] == ["x.md"]


def test_check_validation_error_warns_exit_0(args, fixture_vault, capsys):
    base, _ = args
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace("model: opus", "model: gpt"), encoding="utf-8")
    assert main(base + ["--check"]) == 0
    assert capsys.readouterr().out.startswith("team-sync: aviso: Equipe/QA: model 'gpt' inválido")


def test_manual_validation_error_exit_1_lists_all_problems(args, fixture_vault, capsys):
    base, _ = args
    qa = fixture_vault / "Equipe/QA.md"
    qa.write_text(qa.read_text(encoding="utf-8").replace("model: opus", "model: gpt").replace("status: ativa", "status: x"), encoding="utf-8")
    assert main(base) == 1
    err = capsys.readouterr().err
    assert "model 'gpt' inválido" in err and "status 'x' inválido" in err


def test_manual_forces_and_lists_changes(args, capsys):
    base, _ = args
    assert main(base) == 0
    assert capsys.readouterr().out == "team-sync: gravados: CLAUDE.md, frontend, qa\n"
    assert main(base) == 0
    assert capsys.readouterr().out == "team-sync: nada mudou\n"


def test_dry_run_prints_diff(args, capsys):
    base, out = args
    assert main(base + ["--dry-run"]) == 0
    assert "+name: frontend" in capsys.readouterr().out
    assert not out.exists()


def test_check_warns_when_claude_md_unmanaged(args, tmp_path, capsys):
    base, out = args
    (tmp_path / "CLAUDE.md").write_text("meu CLAUDE.md\n", encoding="utf-8")
    assert main(base + ["--check"]) == 0
    printed = capsys.readouterr().out
    assert "team-sync: equipe atualizada: frontend, qa" in printed
    assert "aviso: " in printed and "não é gerenciado; rode /team-sync para adotar" in printed
    assert (tmp_path / "CLAUDE.md").read_text(encoding="utf-8") == "meu CLAUDE.md\n"


def test_manual_adopts_unmanaged_claude_md(args, tmp_path, capsys):
    base, _ = args
    (tmp_path / "CLAUDE.md").write_text("meu CLAUDE.md\n", encoding="utf-8")
    assert main(base) == 0
    assert "CLAUDE.md" in capsys.readouterr().out
    backups = list(tmp_path.glob("CLAUDE.md.bak-*"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == "meu CLAUDE.md\n"


def test_check_unexpected_error_warns_exit_0(args, monkeypatch, capsys):
    base, _ = args
    import team_sync.cli as cli

    def boom(*a, **k):
        raise RuntimeError("falha inesperada")

    monkeypatch.setattr(cli, "sync", boom)
    assert main(base + ["--check"]) == 0
    assert capsys.readouterr().out == "team-sync: aviso: falha inesperada\n"
