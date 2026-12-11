from fastapi.testclient import TestClient

from backend import seed, store
from backend.main import app


def test_seed_counts(capsys):
    seed.main()
    assert capsys.readouterr().out.strip() == (
        "Seeded 25 claims, 50 policies, 49 customers, 3 plans, 3 handlers"
    )


def test_seed_rebuilds_from_scratch(client):
    client.post("/api/claims/CLM-1001/start", json={"thread_id": "t1"})
    store.seed()
    assert client.get("/api/claims/CLM-1001").json()["status"] == "waiting"


def test_startup_builds_a_missing_database(tmp_path, monkeypatch):
    missing = tmp_path / "new.db"
    monkeypatch.setenv("UNDERCOVER_DB", str(missing))
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
    assert missing.exists()
