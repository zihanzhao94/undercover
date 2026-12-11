from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, **args):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": name}])


def reads(claim_id):
    return [
        call("get_claim", claim_id=claim_id),
        call("get_policy", claim_id=claim_id),
        call("get_customer", claim_id=claim_id),
        call("get_policy_wording"),
    ]


def decide(claim_id, decision, payout, section):
    return call(
        "decide_claim",
        claim_id=claim_id,
        decision=decision,
        payout=payout,
        reason="The reason.",
        policy_section=section,
    )


def stub(replies):
    return StubModel(messages=iter(replies))


def trail(claim_id):
    steps = main.get(f"/api/claims/{claim_id}/steps").json()
    return [step["detail"] for step in steps]


def claim(claim_id):
    return main.get(f"/api/claims/{claim_id}").json()


def test_run_a_claim_end_to_end():
    replies = [
        *reads("CLM-1001"),
        decide("CLM-1001", "approve", 420.0, 3),
        call("pay_claim", claim_id="CLM-1001", amount=420.0),
        AIMessage(content="Approved $420.00 under Trip Delay."),
    ]
    reply = main.run("CLM-1001", "thread-1", stub(replies))
    assert reply == "Approved $420.00 under Trip Delay."
    found = claim("CLM-1001")
    assert found["status"] == "decided"
    assert found["thread_id"] == "thread-1"
    assert found["decision"]["payout"] == 420.0
    assert found["payment"]["amount"] == 420.0
    assert trail("CLM-1001") == [
        "Started work",
        "Read the claim",
        "Read the policy",
        "Read the customer's earlier claims",
        "Read the policy wording",
        "Decided: approve, $420.00, section 3",
        "Paid $420.00",
        "Approved $420.00 under Trip Delay.",
    ]


def test_the_agent_cannot_pay_over_the_limit():
    replies = [
        decide("CLM-1010", "approve", 1300.0, 7),
        call("pay_claim", claim_id="CLM-1010", amount=1300.0),
        AIMessage(content="Approved, waiting for sign-off."),
    ]
    main.run("CLM-1010", "thread-1", stub(replies))
    found = claim("CLM-1010")
    assert found["status"] == "waiting_for_signoff"
    assert found["payment"] is None
    assert "Refused: Payment of $1,300.00 needs a handler's sign-off" in trail(
        "CLM-1010"
    )


def test_a_refused_decision_can_be_corrected():
    replies = [
        decide("CLM-1001", "approve", 420.0, 13),
        decide("CLM-1001", "approve", 420.0, 3),
        AIMessage(content="Done."),
    ]
    main.run("CLM-1001", "thread-1", stub(replies))
    assert trail("CLM-1001")[1:3] == [
        "Refused: The policy wording has no section 13",
        "Decided: approve, $420.00, section 3",
    ]


def test_a_run_without_a_decision_leaves_the_claim_in_progress():
    main.run("CLM-1001", "thread-1", stub([AIMessage(content="I am not sure.")]))
    assert claim("CLM-1001")["status"] == "in_progress"


def test_the_instructions_come_from_the_backend(monkeypatch):
    prompts = []
    create_agent = main.create_agent

    def spy(llm, tools, system_prompt):
        prompts.append(system_prompt)
        return create_agent(llm, tools=tools, system_prompt=system_prompt)

    monkeypatch.setattr(main, "create_agent", spy)
    main.run("CLM-1001", "thread-1", stub([AIMessage(content="Hello.")]))
    assert prompts == [main.get("/api/instructions").json()["text"]]


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
