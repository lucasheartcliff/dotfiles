import pytest

from team_sync.claude_md import MARKER, claude_md_diff, sync_claude_md
from team_sync.sync import OwnershipError


def test_writes_filtered_body_with_marker(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    assert sync_claude_md(fixture_vault, target, adopt=False) == "CLAUDE.md"
    assert target.read_text(encoding="utf-8") == (
        f"{MARKER}\n\n# Global Development Standards\n\n## Behavior\n"
        "- [x] Ler antes de agir.\n- Never modify .env\n"
    )


def test_unchanged_returns_none(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    sync_claude_md(fixture_vault, target, adopt=False)
    assert sync_claude_md(fixture_vault, target, adopt=False) is None


def test_unmanaged_without_adopt_raises_and_keeps_file(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    target.write_text("manual\n", encoding="utf-8")
    with pytest.raises(OwnershipError, match="não é gerenciado"):
        sync_claude_md(fixture_vault, target, adopt=False)
    assert target.read_text(encoding="utf-8") == "manual\n"


def test_adopt_backs_up_then_writes(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    target.write_text("manual\n", encoding="utf-8")
    assert sync_claude_md(fixture_vault, target, adopt=True) == "CLAUDE.md"
    backup = next(tmp_path.glob("CLAUDE.md.bak-*"))
    assert backup.read_text(encoding="utf-8") == "manual\n"
    assert target.read_text(encoding="utf-8").startswith(MARKER)


def test_dry_run_writes_nothing(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    assert sync_claude_md(fixture_vault, target, adopt=True, dry_run=True) == "CLAUDE.md"
    assert not target.exists()
    assert "+# Global Development Standards" in claude_md_diff(fixture_vault, target)


def test_local_edit_of_managed_file_is_kept_without_adopt(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    sync_claude_md(fixture_vault, target, adopt=False)
    target.write_text(target.read_text(encoding="utf-8") + "- my local rule\n", encoding="utf-8")
    with pytest.raises(OwnershipError, match="editado localmente"):
        sync_claude_md(fixture_vault, target, adopt=False)
    assert target.read_text(encoding="utf-8").endswith("- my local rule\n")


def test_local_edit_is_backed_up_when_adopting(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    sync_claude_md(fixture_vault, target, adopt=False)
    target.write_text(target.read_text(encoding="utf-8") + "- my local rule\n", encoding="utf-8")
    assert sync_claude_md(fixture_vault, target, adopt=True) == "CLAUDE.md"
    backup = next(tmp_path.glob("CLAUDE.md.bak-*"))
    assert backup.read_text(encoding="utf-8").endswith("- my local rule\n")


def test_vault_change_updates_unedited_managed_file(fixture_vault, tmp_path):
    target = tmp_path / "CLAUDE.md"
    sync_claude_md(fixture_vault, target, adopt=False)
    note = fixture_vault / "Normativas/CLAUDE.md"
    note.write_text(note.read_text(encoding="utf-8").replace("Ler antes", "Sempre ler antes"), encoding="utf-8")
    assert sync_claude_md(fixture_vault, target, adopt=False) == "CLAUDE.md"
    assert "Sempre ler antes" in target.read_text(encoding="utf-8")
