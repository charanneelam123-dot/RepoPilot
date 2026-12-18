import pytest


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setenv("REPOPILOT_DB", str(tmp_path / "reports.db"))
    monkeypatch.delenv("REPOPILOT_EMBED", raising=False)
    monkeypatch.delenv("REPOPILOT_GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("REPOPILOT_REVIEW_KEY", raising=False)
