import json
import sqlite3
from contextlib import closing
from itertools import repeat

import pytest
from langchain_core.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelRateLimitError,
    ModelTimeoutError,
)
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from agent import __main__ as cli
from agent import api, harness, work
from agent.api import BackendError
from agent.tests.scripted import approval, call, calls, decision, scripted
from agent.tools import CLAIM_TOOLS

PROVIDER_ERROR = ValueError({"message": "Provider returned error", "code": 502})


def steps(client, claim_id):
    found = client.get(f"/api/claims/{claim_id}/steps").json()
    return [(step["kind"], step["content"]) for step in found]


def status(client, claim_id):
    return client.get(f"/api/claims/{claim_id}").json()["status"]


def test_tools_are_named_after_backend_operations(client):
    operations = {
        operation["operationId"]
        for path in client.get("/openapi.json").json()["paths"].values()
        for operation in path.values()
    }
    names = [t.name for t in CLAIM_TOOLS]
    assert names == [
        "get_claim",
        "get_policy",
        "get_claim_history",
        "list_sections",
        "get_section",
        "record_decision",
        "pay_claim",
    ]
    assert set(names) <= operations


def test_the_model_never_names_the_claim_policy_or_customer():
    arguments = {name for tool in CLAIM_TOOLS for name in tool.args}
    assert arguments == {
        "document",
        "number",
        "decision",
        "payout",
        "section",
        "reason",
        "amount",
    }


def test_a_claim_named_by_the_model_is_ignored(client, use_model):
    other = call("get_claim", claim_id="CLM-1002")
    model = use_model(scripted(CLM_1001=[other, *approval(420.0)]))
    work.work_claim("CLM-1001", "t-1", None)
    assert "CLM-1002" not in model.prompts["CLM-1001"][1][-1].text


def test_a_customer_with_no_earlier_claims_is_not_a_blank(use_model):
    model = use_model(
        scripted(CLM_1003=[call("get_claim_history"), decision("refer"), *DONE])
    )
    work.work_claim("CLM-1003", "t-1", None)
    assert model.prompts["CLM-1003"][1][-1].text == "[]"


def test_a_claim_is_approved_and_paid(client, use_model):
    use_model(
        scripted(
            CLM_1001=[
                call("get_claim"),
                call("get_policy"),
                call("get_claim_history"),
                decision("approve", 420.0),
                call("pay_claim", "Paying now.", amount=420.0),
                AIMessage(content="Approved for $420.00."),
            ]
        )
    )
    assert (
        work.work_claim("CLM-1001", "t-1", None) == "CLM-1001  approve  $420.00, paid"
    )

    claim = client.get("/api/claims/CLM-1001").json()
    assert (claim["status"], claim["thread_id"]) == ("decided", "t-1")
    assert claim["payment"]["amount"] == 420.0

    recorded = steps(client, "CLM-1001")
    assert [kind for kind, _ in recorded] == [
        *(["tool_call", "tool_result"] * 4),
        "message",
        "tool_call",
        "tool_result",
        "message",
    ]
    assert recorded[0][1] == "get_claim()"
    assert recorded[1][1].startswith('get_claim: {"claim_id":"CLM-1001"')
    assert recorded[8][1] == "Paying now."
    assert recorded[-1][1] == "Approved for $420.00."


def test_the_first_prompt_is_the_instructions_and_the_claim_id(
    client, use_model, database
):
    model = use_model(scripted(CLM_1003=[decision("refer")] + DONE))
    work.work_claim("CLM-1003", "t-1", None)
    system, human = model.prompts["CLM-1003"][0]
    assert isinstance(system, SystemMessage)
    assert system.text == client.get("/api/instructions").json()["claim"]
    assert isinstance(human, HumanMessage)
    assert human.text == "Claim CLM-1003"
    with closing(sqlite3.connect(database)) as db:
        texts = [text for (text,) in db.execute("SELECT text FROM sections")]
    sentences = [s for text in texts for s in text.split(". ") if len(s) > 40]
    assert len(sentences) > 100
    assert [s for s in sentences if s in system.text] == []


DONE = [AIMessage(content="Done.")]


def test_each_claim_starts_clean(use_model):
    model = use_model(
        scripted(
            CLM_1001=approval(420.0),
            CLM_1003=[decision("decline")] + DONE,
        )
    )
    work.work_claim("CLM-1001", "t-1", None)
    work.work_claim("CLM-1003", "t-2", None)
    assert len(model.prompts["CLM-1003"][0]) == 2
    for prompt in model.prompts["CLM-1003"]:
        assert "CLM-1001" not in str(prompt)


def test_sections_read_are_recorded(client, use_model):
    use_model(
        scripted(
            CLM_1003=[
                call("list_sections"),
                calls(
                    ("get_section", {"document": "manual", "number": 9}),
                    ("get_section", {"document": "wording", "number": 99}),
                    ("get_section", {"document": "novel", "number": 1}),
                ),
                decision("refer"),
                *DONE,
            ]
        )
    )
    work.work_claim("CLM-1003", "t-1", None)
    recorded = steps(client, "CLM-1003")
    [content] = [content for kind, content in recorded if kind == "section_read"]
    section = json.loads(content)
    assert (section["document"], section["number"], section["title"]) == (
        "manual",
        9,
        "Repeat claims",
    )
    results = [content for kind, content in recorded if kind == "tool_result"]
    assert (
        "get_section: Refused with status 404: Section 99 of the wording not found"
        in results
    )


@pytest.mark.parametrize("kind", ["decline", "refer"])
def test_declines_and_referrals_pay_nothing(client, use_model, kind):
    use_model(scripted(CLM_1003=[decision(kind)] + DONE))
    assert work.work_claim("CLM-1003", "t-1", None) == f"CLM-1003  {kind}"
    claim = client.get("/api/claims/CLM-1003").json()
    assert (claim["status"], claim["payment"]) == ("decided", None)


def test_refusals_go_to_the_model_without_a_retry(client, use_model, flaky):
    model = use_model(
        scripted(
            CLM_1002=[
                decision("approve", 0),
                decision("approve", 1350.0),
                call("pay_claim", amount=1350.0),
                *DONE,
            ]
        )
    )
    line = work.work_claim("CLM-1002", "t-1", None)
    assert line == "CLM-1002  approve  $1,350.00, waiting for sign-off"
    invalid, _, held = [prompt[-1] for prompt in model.prompts["CLM-1002"][1:]]
    assert invalid.text.startswith("Refused with status 422")
    assert held.text.startswith("Refused with status 403")
    assert "needs a handler's sign-off" in held.text
    assert flaky.sent.count("POST /api/claims/CLM-1002/decision") == 2
    assert flaky.sent.count("POST /api/claims/CLM-1002/payment") == 1
    claim = client.get("/api/claims/CLM-1002").json()
    assert (claim["status"], claim["payment"]) == ("waiting_for_sign_off", None)


@pytest.mark.parametrize(
    "error",
    [
        ModelTimeoutError("Timed out"),
        ModelRateLimitError("Slow down"),
        ModelAPIError("Bad gateway"),
        PROVIDER_ERROR,
    ],
)
def test_model_errors_are_retried(client, use_model, error):
    read, decide, *rest = approval(420.0)
    model = use_model(
        scripted(CLM_1001=[error, read, error, error, error, decide, *rest])
    )
    assert (
        work.work_claim("CLM-1001", "t-1", None) == "CLM-1001  approve  $420.00, paid"
    )
    assert len(model.prompts["CLM-1001"]) == 8
    assert "error" not in [kind for kind, _ in steps(client, "CLM-1001")]


def test_an_error_that_cannot_pass_is_not_retried(client, use_model):
    model = use_model(scripted(CLM_1001=[ModelAuthenticationError("Bad key")]))
    line = work.work_claim("CLM-1001", "t-1", None)
    assert line == (
        "CLM-1001  failed, back in the queue: ModelAuthenticationError: Bad key"
    )
    assert len(model.prompts["CLM-1001"]) == 1


@pytest.mark.parametrize("status_code", [429, 500, 503])
@pytest.mark.parametrize("path", ["start", "instructions", "steps", "decision"])
def test_backend_errors_are_retried(client, use_model, flaky, path, status_code):
    flaky.errors = [(path, status_code)] * 3
    use_model(scripted(CLM_1001=approval(420.0)))
    assert (
        work.work_claim("CLM-1001", "t-1", None) == "CLM-1001  approve  $420.00, paid"
    )
    assert flaky.errors == []


@pytest.mark.parametrize("path", ["start", "steps", "decision", "payment"])
def test_a_write_whose_answer_is_lost_takes_effect_once(client, use_model, flaky, path):
    model = use_model(scripted(CLM_1001=approval(420.0)))
    flaky.lost = [path]
    assert (
        work.work_claim("CLM-1001", "t-1", None) == "CLM-1001  approve  $420.00, paid"
    )
    assert flaky.lost == []
    assert "Refused" not in str(model.prompts)
    assert [kind for kind, _ in steps(client, "CLM-1001")] == [
        *(["tool_call", "tool_result"] * 3),
        "message",
    ]
    assert client.get("/api/claims/CLM-1001").json()["payment"]["amount"] == 420.0


def test_a_failure_whose_answer_is_lost_counts_once(client, use_model, flaky):
    use_model(scripted(CLM_1001=DONE))
    flaky.lost = ["failure"]
    line = work.work_claim("CLM-1001", "t-1", None)
    assert line.startswith("CLM-1001  failed, back in the queue")
    assert flaky.lost == []
    assert status(client, "CLM-1001") == "waiting"
    assert [kind for kind, _ in steps(client, "CLM-1001")] == ["message", "error"]


def test_a_conflicting_decision_is_reported(client, use_model, flaky):
    model = use_model(
        scripted(
            CLM_1001=[
                decision("decline"),
                decision("approve", 420.0),
                *DONE,
            ]
        )
    )
    flaky.errors = [("decision", 503), ("decision", 503)]
    assert work.work_claim("CLM-1001", "t-1", None) == "CLM-1001  decline"
    refusal = model.prompts["CLM-1001"][-1][-1].text
    assert refusal == "Refused with status 409: Claim CLM-1001 is not in progress"


@pytest.mark.parametrize(
    ("script", "problem"),
    [
        (DONE, "The agent stopped without a decision"),
        (repeat(call("get_claim")), "ModelCallLimitExceeded"),
        ([ModelTimeoutError("Timed out")] * 4, "ModelTimeoutError: Timed out"),
    ],
)
def test_a_claim_without_a_decision_failed(client, use_model, script, problem):
    model = use_model(scripted(CLM_1001=script))
    line = work.work_claim("CLM-1001", "t-1", None)
    assert line.startswith(f"CLM-1001  failed, back in the queue: {problem}")
    assert len(model.prompts["CLM-1001"]) <= 30
    assert status(client, "CLM-1001") == "waiting"
    kind, content = steps(client, "CLM-1001")[-1]
    assert kind == "error"
    assert content.startswith(problem)


def test_an_error_after_approval_still_pays_once(client, use_model):
    error = ModelAuthenticationError("Bad key")
    use_model(scripted(CLM_1001=[decision("approve", 420.0), error]))
    assert (
        work.work_claim("CLM-1001", "t-1", None) == "CLM-1001  approve  $420.00, paid"
    )
    claim = client.get("/api/claims/CLM-1001").json()
    assert (claim["status"], claim["payment"]["amount"]) == ("decided", 420.0)
    assert steps(client, "CLM-1001")[-1] == (
        "error",
        "ModelAuthenticationError: Bad key",
    )


def test_an_error_after_a_large_approval_leaves_it_held(client, use_model):
    error = ModelAuthenticationError("Bad key")
    use_model(scripted(CLM_1002=[decision("approve", 1350.0), error]))
    line = work.work_claim("CLM-1002", "t-1", None)
    assert line == "CLM-1002  approve  $1,350.00, waiting for sign-off"
    assert client.get("/api/claims/CLM-1002").json()["payment"] is None


def test_a_claim_that_is_not_waiting_is_refused(use_model):
    use_model(scripted(CLM_1003=[decision("refer")] + DONE))
    work.work_claim("CLM-1003", "t-1", None)
    with pytest.raises(BackendError, match="409: Claim CLM-1003 is not waiting"):
        work.work_claim("CLM-1003", "t-2", None)


def test_a_named_claim_gets_a_second_try(client, use_model, capsys):
    use_model(scripted(CLM_1001=DONE + approval(420.0)))
    cli.main(["CLM-1001"])
    assert capsys.readouterr().out.splitlines() == [
        "CLM-1001  failed, back in the queue: The agent stopped without a decision",
        "CLM-1001  approve  $420.00, paid",
    ]


def test_a_named_claim_that_fails_twice_is_left_for_a_handler(
    client, use_model, capsys
):
    use_model(scripted(CLM_1001=DONE * 2))
    cli.main(["CLM-1001"])
    assert capsys.readouterr().out.splitlines()[1] == (
        "CLM-1001  left for a handler: The agent stopped without a decision"
    )
    assert status(client, "CLM-1001") == "left_for_handler"


def test_a_named_claim_that_does_not_exist():
    with pytest.raises(SystemExit, match="404: Claim CLM-9999 not found"):
        cli.main(["CLM-9999"])


def test_stopping_a_named_claim_puts_it_back(client, monkeypatch):
    def stop(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(work, "run_claim_agent", stop)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["CLM-1001"])
    assert status(client, "CLM-1001") == "waiting"
    assert steps(client, "CLM-1001") == []


def test_a_run_puts_right_what_a_crash_left(client, use_model, capsys, flaky):
    use_model(scripted(CLM_1001=approval(420.0)))
    for claim_id in ("CLM-1001", "CLM-1002", "CLM-1003"):
        body = {"thread_id": "crashed", "run_id": None}
        client.post(f"/api/claims/{claim_id}/start", json=body)
    for claim_id, payout in (("CLM-1002", 1350.0), ("CLM-1003", 240.0)):
        body = {
            "decision": "approve",
            "payout": payout,
            "section": "Section 5",
            "reason": "Covered.",
        }
        client.post(f"/api/claims/{claim_id}/decision", json=body)

    cli.main(["CLM-1001"])
    assert capsys.readouterr().out == "CLM-1001  approve  $420.00, paid\n"
    assert status(client, "CLM-1002") == "waiting_for_sign_off"
    assert client.get("/api/claims/CLM-1002").json()["payment"] is None
    assert client.get("/api/claims/CLM-1003").json()["payment"]["amount"] == 240.0


def test_the_backend_address(monkeypatch):
    monkeypatch.undo()
    monkeypatch.delenv("UNDERCOVER_API", raising=False)
    assert str(api.connect().base_url) == "http://localhost:8000"
    monkeypatch.setenv("UNDERCOVER_API", "http://127.0.0.1:8001")
    assert str(api.connect().base_url) == "http://127.0.0.1:8001"


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert harness.model().model_name == "deepseek/deepseek-v4.1-flash"
    assert harness.model().reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert harness.model().model_name == "openrouter/free"
    assert harness.model().reasoning_effort is None
