import pytest


@pytest.fixture(autouse=True)
def fake_key(monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_KEY", "secret-key-123")
    # Keep tests away from any real Anthropic key or sign-in on this machine.
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE", "ANTHROPIC_CONFIG_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
