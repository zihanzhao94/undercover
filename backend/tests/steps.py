"""The agent's requests to the backend, for tests that act them out."""


def start(client, claim_id, run_id=None, thread_id="t-1"):
    return client.post(
        f"/api/claims/{claim_id}/start",
        json={"thread_id": thread_id, "run_id": run_id},
    )


def step(client, claim_id, kind, content, request_id):
    return client.post(
        f"/api/claims/{claim_id}/steps",
        json={"kind": kind, "content": content, "request_id": request_id},
    )


def decide(client, claim_id, decision, payout):
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "section": "Section 3, Trip Delay",
            "reason": "The delay was covered.",
        },
    )


def pay(client, claim_id, amount):
    return client.post(f"/api/claims/{claim_id}/payment", json={"amount": amount})


def fail(client, claim_id, reason="It broke"):
    return client.post(f"/api/claims/{claim_id}/failure", json={"reason": reason})


def start_run(client, claim_cap=None):
    return client.post("/api/runs", json={"claim_cap": claim_cap}).json()["run_id"]


def save_todos(client, run_id, *claim_ids):
    todos = [{"claim_id": claim_id, "note": "Routine"} for claim_id in claim_ids]
    return client.put(f"/api/runs/{run_id}/todos", json={"todos": todos})


def finish(client, run_id, status="completed", summary="All done."):
    return client.post(
        f"/api/runs/{run_id}/finish", json={"status": status, "summary": summary}
    )
