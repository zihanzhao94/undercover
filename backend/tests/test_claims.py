from fastapi.testclient import TestClient

from backend import seed
from backend.main import app


def test_list_claims(client):
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert [claim["claim_id"] for claim in claims] == sorted(
        claim["claim_id"] for claim in claims
    )
    assert {claim["status"] for claim in claims} == {"waiting"}
    assert claims[0] == {
        "claim_id": "CLM-1001",
        "customer_name": "Maya Patel",
        "claim_type": "trip_delay",
        "summary": "Flight home canceled by the airline, rebooked the next morning",
        "amount_claimed": 420.0,
        "submitted_on": "2026-06-24",
        "status": "waiting",
        "decision": None,
        "payout": None,
        "paid": False,
    }


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["customer_name"] == "Maya Patel"
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["status"] == "waiting"
    assert claim["decision"] is None
    assert claim["payment"] is None


def test_get_policy(client):
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"] == "premium"
    assert policy["add_ons"] == []
    assert policy["trip"]["destination"] == "Rome, Italy"
    assert policy["trip"]["returns_on"] == "2026-06-18"


def test_get_claim_history_leaves_out_personal_details(client):
    response = client.get("/api/customers/CUS-3001/claims")
    history = response.json()
    assert [claim["claim_id"] for claim in history] == ["CLM-0412"]
    for field in ("email", "phone", "address", "date_of_birth"):
        assert field not in response.text


def test_list_sections(client):
    sections = client.get("/api/sections").json()
    numbers = [(s["document"], s["number"]) for s in sections]
    assert numbers == [("wording", n) for n in range(1, 13)] + [
        ("manual", n) for n in range(1, 15)
    ]
    titles = {(s["document"], s["number"]): s for s in sections}
    assert titles["wording", 3]["title"] == "Trip Delay"
    assert "Electronics Plus" in titles["wording", 8]["topics"]
    assert "Family member" in titles["wording", 12]["topics"]
    assert titles["manual", 7]["title"] == "Interpretation notes"
    assert "Wild animals" in titles["manual", 7]["topics"]
    assert "text" not in sections[0]


def test_get_section(client):
    section = client.get("/api/sections/manual/9").json()
    assert section["title"] == "Repeat claims"
    assert section["text"].startswith("Before deciding any claim")
    assert section["text"].endswith("no reason to look harder at the later one.")


def test_get_instructions(client):
    instructions = client.get("/api/instructions").json()
    assert instructions["queue"].startswith("# Running the queue")
    assert instructions["claim"].startswith("# Working a claim")


def test_unknown_ids(client):
    for path in (
        "/api/sections/manual/9999",
        "/api/sections/9999/1",
        "/api/claims/CLM-9999",
        "/api/policies/POL-9999",
        "/api/customers/CUS-9999/claims",
    ):
        response = client.get(path)
        assert response.status_code == 404
        assert "9999" in response.json()["detail"]
        assert "not found" in response.json()["detail"]


def test_seed_command(capsys):
    seed.main()
    assert capsys.readouterr().out == (
        "Seeded 25 claims, 50 policies, 49 customers, 3 handlers "
        "and 26 sections into undercover.db\n"
    )


def test_startup_seeds_a_missing_database(database):
    database.unlink()
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
