def test_queue(client):
    claims = client.get("/api/claims").json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert claims[-1]["claim_id"] == "CLM-1025"
    assert {claim["status"] for claim in claims} == {"waiting"}
    assert {claim["decision"] for claim in claims} == {None}
    assert claims[0] | {"summary": ""} == {
        "claim_id": "CLM-1001",
        "customer_name": "Maya Patel",
        "claim_type": "trip_delay",
        "summary": "",
        "submitted_on": "2026-06-24",
        "amount_claimed": 420.0,
        "status": "waiting",
        "decision": None,
        "payout": None,
        "paid": False,
    }


def test_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert sum(item["amount"] for item in claim["items"]) == 420.0
    assert len(claim["documents"]) == 4
    assert all(document["content"] for document in claim["documents"])
    assert claim["status"] == "waiting"
    assert claim["decision"] is None
    assert claim["sign_off"] is None
    assert claim["payment"] is None


def test_policy(client):
    policy = client.get("/api/claims/CLM-1001/policy").json()
    assert policy["policy_id"] == "POL-2001"
    assert policy["plan"]["plan"] == "premium"
    assert policy["plan"]["trip_delay_waiting_hours"] == 6
    assert policy["plan"]["trip_delay_max"] == 800.0
    assert policy["plan"]["deductible_applies_to"] == ["baggage", "emergency_medical"]
    assert policy["add_ons"] == []
    assert policy["trip"] == {
        "destination": "Rome, Italy",
        "departs_on": "2026-06-10",
        "returns_on": "2026-06-18",
        "trip_cost": 3100.0,
    }


def test_policy_with_an_add_on(client):
    add_ons = client.get("/api/claims/CLM-1009/policy").json()["add_ons"]
    assert [add_on["add_on"] for add_on in add_ons] == ["electronics_plus"]
    assert add_ons[0]["electronics_per_item_limit"] == 1200.0


def test_customer(client):
    customer = client.get("/api/claims/CLM-1001/customer").json()
    assert customer["name"] == "Maya Patel"
    assert [claim["claim_id"] for claim in customer["previous_claims"]] == ["CLM-0412"]


def test_policy_wording(client):
    wording = client.get("/api/policy-wording").json()
    assert wording["version"] == "2026.1"
    assert wording["text"].startswith("# UnderCover Travel Insurance: Policy Wording")


def test_instructions(client):
    text = client.get("/api/instructions").json()["text"]
    assert text.startswith("# The UnderCover Agent")


def test_handlers(client):
    names = [handler["name"] for handler in client.get("/api/handlers").json()]
    assert names == ["Dana Whitfield", "Marcus Oyelaran", "Priya Raman"]


def test_unknown_claim(client):
    for path in ["", "/policy", "/customer"]:
        response = client.get(f"/api/claims/CLM-9999{path}")
        assert response.status_code == 404
        assert response.json() == {"detail": "No claim CLM-9999"}
