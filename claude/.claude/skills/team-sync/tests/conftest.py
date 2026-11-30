import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

FIXTURE_VAULT = Path(__file__).parent / "fixtures" / "vault"


@pytest.fixture
def fixture_vault(tmp_path: Path) -> Path:
    """Copy of the fixture vault that a test may freely modify."""
    target = tmp_path / "vault"
    shutil.copytree(FIXTURE_VAULT, target)
    return target
