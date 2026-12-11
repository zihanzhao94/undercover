import pytest


def start(client, claim_id):
    response = client.post(f"/api/claims/{claim_id}/start", json={"thread_id": "t1"})
    assert response.status_code == 200
    return response.json()


def decide(client, claim_id, decision, payout, section):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "The reason.",
            "policy_section": section,
        },
    )


def pay(client, claim_id, amount):
    return client.post(f"/api/claims/{claim_id}/payment", json={"amount": amount})


def sign_off(client, claim_id, handler_id):
    return client.post(
        f"/api/claims/{claim_id}/sign-off", json={"handler_id": handler_id}
    )


def refusal(response, status, detail):
    assert response.status_code == status
    assert response.json() == {"detail": detail}


@pytest.fixture
def held(client):
    """CLM-1010 approved for $1,300.00, over the limit."""
    start(client, "CLM-1010")
    claim = decide(client, "CLM-1010", "approve", 1300.0, 7).json()
    assert claim["status"] == "waiting_for_signoff"
    return claim


def test_start(client):
    claim = start(client, "CLM-1001")
    assert claim["status"] == "in_progress"
    assert claim["thread_id"] == "t1"


def test_start_again_while_in_progress(client):
    start(client, "CLM-1001")
    response = client.post("/api/claims/CLM-1001/start", json={"thread_id": "t2"})
    assert response.json()["thread_id"] == "t2"


def test_steps(client):
    assert client.get("/api/claims/CLM-1001/steps").json() == []
    client.post("/api/claims/CLM-1001/steps", json={"detail": "Started work"})
    steps = client.post(
        "/api/claims/CLM-1001/steps", json={"detail": "Read the claim"}
    ).json()
    assert [(step["number"], step["detail"]) for step in steps] == [
        (1, "Started work"),
        (2, "Read the claim"),
    ]
    assert all(step["at"] for step in steps)
    assert client.get("/api/claims/CLM-1001/steps").json() == steps


def test_steps_on_an_unknown_claim(client):
    refusal(client.get("/api/claims/CLM-9999/steps"), 404, "No claim CLM-9999")


def test_approve_and_pay_under_the_limit(client):
    start(client, "CLM-1001")
    claim = decide(client, "CLM-1001", "approve", 420.0, 3).json()
    assert claim["status"] == "decided"
    decision = claim["decision"]
    assert decision["decision"] == "approve"
    assert decision["payout"] == 420.0
    assert decision["reason"] == "The reason."
    assert decision["policy_section"]["number"] == 3
    assert decision["policy_section"]["title"] == "Trip Delay"
    assert decision["policy_section"]["text"].startswith("We pay when your carrier")
    paid = pay(client, "CLM-1001", 420.0).json()
    assert paid["payment"]["amount"] == 420.0
    queue = client.get("/api/claims").json()
    assert queue[0]["paid"] is True
    assert queue[0]["decision"] == "approve"
    refusal(pay(client, "CLM-1001", 420.0), 409, "CLM-1001 has already been paid")


def test_payment_over_the_limit_needs_a_sign_off(client, held):
    refusal(
        pay(client, "CLM-1010", 1300.0),
        409,
        "Payment of $1,300.00 needs a handler's sign-off",
    )
    assert client.get("/api/claims/CLM-1010").json()["payment"] is None


def test_sign_off_then_pay(client, held):
    claim = sign_off(client, "CLM-1010", "HND-01").json()
    assert claim["status"] == "decided"
    assert claim["sign_off"]["handler_id"] == "HND-01"
    assert claim["sign_off"]["name"] == "Dana Whitfield"
    assert pay(client, "CLM-1010", 1300.0).json()["payment"]["amount"] == 1300.0


def test_payout_at_the_limit_is_not_held(client):
    start(client, "CLM-1010")
    assert decide(client, "CLM-1010", "approve", 1000.0, 7).json()["status"] == (
        "decided"
    )
    assert pay(client, "CLM-1010", 1000.0).status_code == 200


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_decline_or_refer(client, decision):
    start(client, "CLM-1001")
    claim = decide(client, "CLM-1001", decision, 0, 3).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["payout"] == 0
    refusal(pay(client, "CLM-1001", 0), 409, "CLM-1001 has not been approved")


def test_decide_a_claim_not_in_progress(client):
    refusal(
        decide(client, "CLM-1001", "approve", 420.0, 3),
        409,
        "CLM-1001 is not in progress",
    )


def test_decide_twice(client):
    start(client, "CLM-1001")
    decide(client, "CLM-1001", "decline", 0, 3)
    refusal(
        decide(client, "CLM-1001", "approve", 420.0, 3),
        409,
        "CLM-1001 is not in progress",
    )


def test_start_a_decided_claim(client, held):
    refusal(
        client.post("/api/claims/CLM-1010/start", json={"thread_id": "t2"}),
        409,
        "CLM-1010 has already been decided",
    )


def test_sign_off_a_claim_not_waiting_for_sign_off(client):
    refusal(
        sign_off(client, "CLM-1001", "HND-01"),
        409,
        "CLM-1001 is not waiting for sign-off",
    )


def test_pay_another_amount(client, held):
    sign_off(client, "CLM-1010", "HND-02")
    refusal(pay(client, "CLM-1010", 1350.0), 409, "The payout on CLM-1010 is $1,300.00")


@pytest.mark.parametrize("payout", [0, 1350.01])
def test_approval_out_of_range(client, payout):
    start(client, "CLM-1010")
    refusal(
        decide(client, "CLM-1010", "approve", payout, 7),
        422,
        "An approval pays more than $0.00 and no more than the $1,350.00 claimed",
    )


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_decline_or_refer_with_a_payout(client, decision):
    start(client, "CLM-1001")
    refusal(
        decide(client, "CLM-1001", decision, 10.0, 3),
        422,
        "A decline or a referral pays $0.00",
    )


def test_unknown_section(client):
    start(client, "CLM-1001")
    refusal(
        decide(client, "CLM-1001", "approve", 420.0, 13),
        422,
        "The policy wording has no section 13",
    )


def test_unknown_handler(client, held):
    refusal(sign_off(client, "CLM-1010", "HND-99"), 422, "No handler HND-99")


def test_unknown_decision(client):
    start(client, "CLM-1001")
    assert decide(client, "CLM-1001", "maybe", 0, 3).status_code == 422
