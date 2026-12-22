import signal

import pytest
from langchain_core.exceptions import ModelAuthenticationError
from langchain_core.messages import AIMessage, HumanMessage

from agent import __main__ as cli
from agent import main
from agent.tests.scripted import approval, call, calls, decision, scripted

DONE = [AIMessage(content="Done.")]
SUMMARY = AIMessage(content="All worked.")
NO_DECISION = "The agent stopped without a decision"


def plan(*claim_ids):
    todos = [{"claim_id": claim_id, "note": "Routine"} for claim_id in claim_ids]
    return call("save_todos", todos=todos)


def work(claim_id):
    return call("work_claim", claim_id=claim_id)


def declined(claim_id):
    return [decision(claim_id, "decline"), *DONE]


def statuses(client):
    return {c["claim_id"]: c["status"] for c in client.get("/api/claims").json()}


def waiting(client):
    return [claim for claim, status in statuses(client).items() if status == "waiting"]


def latest(client):
    return client.get("/api/runs/latest").json()


def replies(model):
    """Return what the queue agent's tools told it, in order."""
    return [m.text for m in model.prompts["queue"][-1] if m.type == "tool"]


def test_a_run_works_every_claim_in_the_order_the_agent_chose(
    client, use_model, capsys
):
    order = [f"CLM-{number}" for number in range(1025, 1000, -1)]
    use_model(
        scripted(
            queue=[call("list_claims"), plan(*order), *map(work, order), SUMMARY],
            **{claim_id.replace("-", "_"): declined(claim_id) for claim_id in order},
        )
    )
    cli.main([])
    lines = [f"{claim_id}  decline" for claim_id in order]
    counts = "Claims worked: 25 (25 declined)."
    assert capsys.readouterr().out.splitlines() == [*lines, counts, "All worked."]
    assert waiting(client) == []
    run = latest(client)
    assert (run["status"], run["claim_cap"]) == ("completed", None)
    assert run["summary"] == f"{counts}\nAll worked."
    assert [todo["claim_id"] for todo in run["todos"]] == order


def test_a_cap_leaves_the_rest_waiting(client, use_model):
    model = use_model(
        scripted(
            queue=[
                plan("CLM-1004", "CLM-1002", "CLM-1003"),
                plan("CLM-1004", "CLM-1002"),
                work("CLM-1004"),
                work("CLM-1002"),
                plan("CLM-1004", "CLM-1002", "CLM-1003"),
                work("CLM-1003"),
                SUMMARY,
            ],
            CLM_1004=declined("CLM-1004"),
            CLM_1002=approval("CLM-1002", 1350.0),
        )
    )
    cli.main(["--cap", "2"])
    told = replies(model)
    too_long = "Refused with status 422: The list has 3 claims, over this run's cap"
    assert told[0].startswith(too_long)
    assert told[3] == "CLM-1002  approve  $1,350.00, waiting for sign-off"
    assert told[4].startswith(too_long)
    assert told[5] == (
        "CLM-1003  not worked: 409: Claim CLM-1003 is not on the to-do list"
    )
    assert len(waiting(client)) == 23
    run = latest(client)
    assert run["status"] == "completed"
    assert run["summary"].startswith(
        "Claims worked: 2 (1 approved and waiting for sign-off, 1 declined)."
    )


def test_a_failed_claim_keeps_its_place_and_is_tried_again(client, use_model, capsys):
    model = use_model(
        scripted(
            queue=[
                plan("CLM-1001", "CLM-1002"),
                work("CLM-1001"),
                work("CLM-1002"),
                call("list_claims"),
                plan("CLM-1002", "CLM-1003"),
                work("CLM-1003"),
                plan("CLM-1002", "CLM-1001"),
                work("CLM-1001"),
                SUMMARY,
            ],
            CLM_1001=DONE + approval("CLM-1001", 420.0),
            CLM_1002=declined("CLM-1002"),
        )
    )
    cli.main(["--cap", "2"])
    told = replies(model)
    assert told[1] == f"CLM-1001  failed, back in the queue: {NO_DECISION}"
    assert "CLM-1001  to_do  Routine\nCLM-1002  done  Routine" in told[3]
    assert "a cap of 2 claims" in told[3]
    assert "Already started, so keep on the list: CLM-1001" in told[4]
    assert "CLM-1003 is not on the to-do list" in told[5]
    assert capsys.readouterr().out.splitlines() == [
        f"CLM-1001  failed, back in the queue: {NO_DECISION}",
        "CLM-1002  decline",
        "CLM-1001  approve  $420.00, paid",
        "Claims worked: 2 (1 approved and paid, 1 declined).",
        "All worked.",
    ]
    assert statuses(client)["CLM-1001"] == "decided"
    assert len(waiting(client)) == 23
    assert latest(client)["status"] == "completed"


def test_a_claim_that_fails_twice_does_not_stop_the_run(client, use_model):
    use_model(
        scripted(
            queue=[
                plan("CLM-1001", "CLM-1002"),
                work("CLM-1001"),
                work("CLM-1001"),
                work("CLM-1002"),
                SUMMARY,
            ],
            CLM_1001=DONE * 2,
            CLM_1002=declined("CLM-1002"),
        )
    )
    cli.main(["--cap", "2"])
    assert statuses(client)["CLM-1001"] == "left_for_handler"
    assert statuses(client)["CLM-1002"] == "decided"
    run = latest(client)
    assert run["status"] == "completed"
    assert [todo["state"] for todo in run["todos"]] == ["left_for_handler", "done"]
    assert run["summary"].startswith(
        "Claims worked: 2 (1 left for a handler, 1 declined)."
    )


def test_an_agent_that_misses_a_claim_is_sent_back(client, use_model):
    model = use_model(
        scripted(
            queue=[
                plan("CLM-1005"),
                work("CLM-1005"),
                AIMessage(content="Finished early."),
                plan("CLM-1005", "CLM-1001"),
                work("CLM-1001"),
                SUMMARY,
            ],
            CLM_1005=declined("CLM-1005"),
            CLM_1001=declined("CLM-1001"),
        )
    )
    cli.main(["--cap", "2"])
    reminders = [
        m.text for m in model.prompts["queue"][-1][2:] if isinstance(m, HumanMessage)
    ]
    assert len(reminders) == 1
    assert "Still to work: CLM-1001." in reminders[0]
    run = latest(client)
    assert run["status"] == "completed"
    assert run["summary"] == "Claims worked: 2 (2 declined).\nAll worked."
    assert len(waiting(client)) == 23


def test_an_agent_that_ignores_reminders_ends_incomplete(client, use_model, capsys):
    model = use_model(
        scripted(
            queue=[plan("CLM-1005"), work("CLM-1005"), *[SUMMARY] * 4],
            CLM_1005=declined("CLM-1005"),
        )
    )
    cli.main(["--cap", "3"])
    assert len(model.prompts["queue"]) == 6
    run = latest(client)
    assert run["status"] == "incomplete"
    assert run["summary"] == (
        "Claims worked: 1 (1 declined).\nAll worked.\n"
        "Still waiting: CLM-1001, CLM-1002."
    )
    assert capsys.readouterr().out == f"CLM-1005  decline\n{run['summary']}\n"


def test_the_queue_agent_never_sees_a_story(client, use_model):
    model = use_model(
        scripted(
            queue=[
                call("list_claims"),
                plan("CLM-1001"),
                work("CLM-1001"),
                call("list_claims"),
                SUMMARY,
            ],
            CLM_1001=approval("CLM-1001", 420.0),
        )
    )
    cli.main(["--cap", "1"])
    messages = str(model.prompts["queue"][-1])
    assert "CLM-1025" in messages
    for claim_id in statuses(client):
        claim = client.get(f"/api/claims/{claim_id}").json()
        assert claim["story"][:60] not in messages
        assert claim["customer_name"] not in messages
        for document in claim["documents"]:
            assert document["content"][:60] not in messages


def test_claims_asked_for_together_are_worked_in_turn(client, use_model, monkeypatch):
    use_model(
        scripted(
            queue=[
                plan("CLM-1001", "CLM-1002"),
                calls(
                    ("work_claim", {"claim_id": "CLM-1001"}),
                    ("work_claim", {"claim_id": "CLM-1002"}),
                ),
                SUMMARY,
            ],
            CLM_1001=declined("CLM-1001"),
            CLM_1002=declined("CLM-1002"),
        )
    )
    events = []
    real_work = main.work

    def watched_work(claim_id, thread_id):
        events.append(claim_id)
        real_work(claim_id, thread_id)
        events.append(claim_id)

    monkeypatch.setattr(main, "work", watched_work)
    cli.main(["--cap", "2"])
    assert events[0] == events[1]
    assert events[2] == events[3]
    assert sorted(events) == ["CLM-1001", "CLM-1001", "CLM-1002", "CLM-1002"]


def test_a_queue_agent_that_fails_closes_the_run(client, use_model, capsys):
    use_model(
        scripted(
            queue=[
                plan("CLM-1001", "CLM-1002"),
                work("CLM-1001"),
                ModelAuthenticationError("Bad key"),
            ],
            CLM_1001=declined("CLM-1001"),
        )
    )
    cli.main(["--cap", "2"])
    run = latest(client)
    assert run["status"] == "incomplete"
    assert run["summary"] == (
        "Claims worked: 1 (1 declined).\n"
        "The run stopped early. ModelAuthenticationError: Bad key\n"
        "Still waiting: CLM-1002."
    )
    assert capsys.readouterr().out.endswith(f"{run['summary']}\n")
    assert "in_progress" not in statuses(client).values()


def test_a_queue_agent_that_loops_is_stopped(client, use_model):
    model = use_model(scripted(queue=[call("list_claims")] * 100))
    cli.main(["--cap", "1"])
    assert len(model.prompts["queue"]) == 25
    assert "ModelCallLimitExceededError" in latest(client)["summary"]


def test_stopping_a_run_stops_after_the_claim_in_hand(
    client, use_model, monkeypatch, capsys
):
    use_model(
        scripted(
            queue=[
                plan("CLM-1001", "CLM-1002"),
                calls(
                    ("work_claim", {"claim_id": "CLM-1001"}),
                    ("work_claim", {"claim_id": "CLM-1002"}),
                ),
            ],
        )
    )
    worked = []

    def interrupted_work(claim_id, thread_id):
        worked.append(claim_id)
        press_ctrl_c = signal.getsignal(signal.SIGINT)
        assert callable(press_ctrl_c)
        press_ctrl_c(signal.SIGINT, None)

    monkeypatch.setattr(main, "work", interrupted_work)
    before = signal.getsignal(signal.SIGINT)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["--cap", "2"])
    assert signal.getsignal(signal.SIGINT) is before
    assert len(worked) == 1
    assert len(waiting(client)) == 25
    run = latest(client)
    assert run["status"] == "incomplete"
    assert run["summary"] == (
        "Claims worked: 0.\nThe run was stopped before it finished.\n"
        "Still waiting: CLM-1001, CLM-1002."
    )
    assert capsys.readouterr().out.endswith(f"{run['summary']}\n")


def test_nothing_waiting(client, use_model, capsys, database):
    for claim_id in statuses(client):
        body = {"thread_id": "t-1", "run_id": None}
        client.post(f"/api/claims/{claim_id}/start", json=body)
        body = {
            "decision": "decline",
            "payout": 0,
            "section": "Section 9",
            "reason": "Excluded.",
        }
        client.post(f"/api/claims/{claim_id}/decision", json=body)
    model = use_model(scripted())
    cli.main([])
    assert capsys.readouterr().out == "No claims are waiting.\n"
    assert model.prompts == {}
    assert latest(client) is None


def test_a_finish_whose_answer_is_lost(client, use_model, flaky, capsys):
    use_model(
        scripted(
            queue=[plan("CLM-1001"), work("CLM-1001"), SUMMARY],
            CLM_1001=declined("CLM-1001"),
        )
    )
    flaky.lost = ["finish"]
    cli.main(["--cap", "1"])
    assert flaky.lost == []
    run = latest(client)
    assert run["status"] == "completed"
    assert capsys.readouterr().out == f"CLM-1001  decline\n{run['summary']}\n"


@pytest.mark.parametrize("args", [["--cap", "0"], ["CLM-1001", "--cap", "5"]])
def test_commands_that_make_no_sense(args, capsys):
    with pytest.raises(SystemExit):
        cli.main(args)
    assert "error" in capsys.readouterr().err
