import sqlite3
from contextlib import closing

import pytest

from backend.tests.steps import (
    decide,
    fail,
    finish,
    pay,
    save_todos,
    start,
    start_run,
)


def latest(client):
    return client.get("/api/runs/latest").json()


def states(client):
    return [(todo["claim_id"], todo["state"]) for todo in latest(client)["todos"]]


def statuses(client, *claim_ids):
    claims = {c["claim_id"]: c["status"] for c in client.get("/api/claims").json()}
    return [claims[claim_id] for claim_id in claim_ids]


def test_no_run_yet(client):
    assert latest(client) is None


def test_the_list_keeps_its_order_and_follows_the_claims(client):
    run_id = start_run(client)
    response = save_todos(
        client, run_id, "CLM-1004", "CLM-1002", "CLM-1003", "CLM-1001", "CLM-1005"
    )
    assert response.status_code == 200
    assert response.json() == latest(client)

    start(client, "CLM-1004", run_id)
    decide(client, "CLM-1004", "decline", 0)
    start(client, "CLM-1002", run_id)
    decide(client, "CLM-1002", "approve", 1350.0)
    for _ in range(2):
        start(client, "CLM-1003", run_id)
        fail(client, "CLM-1003")
    start(client, "CLM-1001", run_id)

    assert states(client) == [
        ("CLM-1004", "done"),
        ("CLM-1002", "done"),
        ("CLM-1003", "left_for_handler"),
        ("CLM-1001", "in_progress"),
        ("CLM-1005", "to_do"),
    ]


def test_finishing_a_run(client):
    run_id = start_run(client, 5)
    assert latest(client)["status"] == "running"
    assert latest(client)["finished_at"] is None
    run = finish(client, run_id).json()
    assert run == latest(client)
    assert (run["claim_cap"], run["status"], run["summary"]) == (
        5,
        "completed",
        "All done.",
    )
    assert finish(client, run_id).status_code == 409
    assert save_todos(client, run_id, "CLM-1001").status_code == 409
    assert save_todos(client, 99, "CLM-1001").status_code == 404


def test_the_cap_must_be_at_least_one(client):
    assert client.post("/api/runs", json={"claim_cap": 0}).status_code == 422


@pytest.mark.parametrize(
    ("claim_ids", "problem"),
    [
        (["CLM-1001", "CLM-1002", "CLM-1003", "CLM-1004"], "over this run's cap of 3"),
        (["CLM-1001", "CLM-1002", "CLM-1002"], "more than once"),
        (["CLM-1001", "CLM-9999"], "Not waiting in the queue: CLM-9999"),
        (["CLM-1001", "CLM-1009"], "Not waiting in the queue: CLM-1009"),
        (["CLM-1002", "CLM-1003"], "Already started, so keep on the list: CLM-1001"),
    ],
)
def test_lists_that_break_the_rules(client, claim_ids, problem):
    start(client, "CLM-1009")
    decide(client, "CLM-1009", "decline", 0)
    run_id = start_run(client, 3)
    save_todos(client, run_id, "CLM-1001", "CLM-1002")
    start(client, "CLM-1001", run_id)
    fail(client, "CLM-1001")

    response = save_todos(client, run_id, *claim_ids)
    assert response.status_code == 422
    assert problem in response.json()["detail"]
    assert [claim_id for claim_id, _ in states(client)] == ["CLM-1001", "CLM-1002"]


def test_a_list_can_be_reordered_around_a_finished_claim(client):
    run_id = start_run(client, 3)
    save_todos(client, run_id, "CLM-1001", "CLM-1002", "CLM-1003")
    start(client, "CLM-1001", run_id)
    decide(client, "CLM-1001", "decline", 0)
    response = save_todos(client, run_id, "CLM-1004", "CLM-1002", "CLM-1001")
    assert response.status_code == 200
    assert states(client) == [
        ("CLM-1004", "to_do"),
        ("CLM-1002", "to_do"),
        ("CLM-1001", "done"),
    ]


def test_a_run_only_starts_claims_on_its_list(client):
    run_id = start_run(client, 1)
    save_todos(client, run_id, "CLM-1001")
    response = start(client, "CLM-1002", run_id)
    assert response.status_code == 409
    assert response.json()["detail"] == "Claim CLM-1002 is not on the to-do list"
    finish(client, run_id)
    assert start(client, "CLM-1001", run_id).status_code == 409
    assert statuses(client, "CLM-1001", "CLM-1002") == ["waiting", "waiting"]


def test_a_run_starts_no_more_claims_than_its_cap(client, database):
    run_id = start_run(client, 2)
    save_todos(client, run_id, "CLM-1001", "CLM-1002")
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("UPDATE runs SET claim_cap = 1")
    start(client, "CLM-1001", run_id)
    fail(client, "CLM-1001")
    response = start(client, "CLM-1002", run_id)
    assert response.status_code == 409
    assert response.json()["detail"] == "This run has already started 1 claims, its cap"
    assert start(client, "CLM-1001", run_id).status_code == 200


def interrupted_run(client):
    """Leave a run partway: one paid, one held, one failed once and in progress."""
    run_id = start_run(client)
    save_todos(client, run_id, "CLM-1001", "CLM-1002", "CLM-1003")
    start(client, "CLM-1001", run_id)
    decide(client, "CLM-1001", "approve", 420.0)
    pay(client, "CLM-1001", 420.0)
    start(client, "CLM-1002", run_id)
    decide(client, "CLM-1002", "approve", 1350.0)
    start(client, "CLM-1003", run_id)
    fail(client, "CLM-1003")
    start(client, "CLM-1003", run_id)
    return run_id


def recover(client, run_id):
    return client.post("/api/recovery")


def start_again(client, run_id):
    return client.post("/api/runs", json={"claim_cap": None})


def finish_incomplete(client, run_id):
    return finish(client, run_id, "incomplete", "It broke.")


@pytest.mark.parametrize("close", [recover, start_again, finish_incomplete])
def test_closing_a_run_puts_only_its_claim_in_progress_back(client, close):
    run_id = interrupted_run(client)
    assert close(client, run_id).status_code == 200
    assert statuses(client, "CLM-1001", "CLM-1002", "CLM-1003") == [
        "decided",
        "waiting_for_sign_off",
        "waiting",
    ]
    # The interruption didn't count: the next failure is only the second
    start(client, "CLM-1003")
    assert fail(client, "CLM-1003").json()["status"] == "left_for_handler"
    assert start(client, "CLM-1004", run_id).status_code == 409


def test_recovery_includes_a_claim_run_by_name(client):
    run_id = interrupted_run(client)
    start(client, "CLM-1009")
    assert client.post("/api/recovery").json() == ["CLM-1003", "CLM-1009"]
    assert statuses(client, "CLM-1009") == ["waiting"]
    run = latest(client)
    assert (run["run_id"], run["status"]) == (run_id, "incomplete")
    assert run["summary"] == "The run was interrupted before it finished."
    assert start(client, "CLM-1009").status_code == 200
    assert fail(client, "CLM-1009").json()["status"] == "waiting"
    assert client.post("/api/recovery").json() == []
