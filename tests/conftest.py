import pytest


@pytest.fixture(autouse=True)
def _isolated_progress(tmp_path, monkeypatch):
    """Every test gets its own progress DB and runs with section gating off unless it opts in."""
    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "progress.db"))
    monkeypatch.setenv("CKA_GATING", "off")
