import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.main import app


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    """Give every test a fresh database, built from data/."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "undercover.db"))
    store.seed()


@pytest.fixture
def client():
    return TestClient(app)
