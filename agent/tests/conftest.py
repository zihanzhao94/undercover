import pytest
from fastapi.testclient import TestClient

from agent import main
from backend import store
from backend.main import app


@pytest.fixture(autouse=True)
def backend(tmp_path, monkeypatch):
    """Point the agent at the backend in-process, on a fresh database."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "undercover.db"))
    store.seed()
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
