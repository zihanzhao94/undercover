"""The UnderCover Agent."""

import os
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolCall, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
READS = {
    "get_claim": "Read the claim",
    "get_policy": "Read the policy",
    "get_customer": "Read the customer's earlier claims",
    "get_policy_wording": "Read the policy wording",
}


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def get(path: str) -> httpx.Response:
    """Send a GET to the backend."""
    with backend() as client:
        return client.get(path)


def post(path: str, body: dict[str, Any]) -> httpx.Response:
    """Send a POST with a JSON body to the backend."""
    with backend() as client:
        return client.post(path, json=body)


def reply(response: httpx.Response) -> str:
    """Return a response's body for the model, or why the backend refused."""
    if response.is_client_error:
        return f"Refused: {response.json()['detail']}"
    response.raise_for_status()
    return response.text


@tool
def get_claim(claim_id: str) -> str:
    """Read a claim: the customer's story, the items claimed and the documents."""
    return reply(get(f"/api/claims/{claim_id}"))


@tool
def get_policy(claim_id: str) -> str:
    """Read the policy a claim is made on: the plan's limits, add-ons and trip."""
    return reply(get(f"/api/claims/{claim_id}/policy"))


@tool
def get_customer(claim_id: str) -> str:
    """Read the customer who made a claim, with their earlier claims."""
    return reply(get(f"/api/claims/{claim_id}/customer"))


@tool
def get_policy_wording() -> str:
    """Read the policy wording, which decides what is covered and what is paid."""
    return reply(get("/api/policy-wording"))


@tool
def decide_claim(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reason: str,
    policy_section: int,
) -> str:
    """Record the decision on a claim, with the payout (0 unless approved), the
    reason in two or three sentences, and the number of the section it rests on."""
    body = {
        "decision": decision,
        "payout": payout,
        "reason": reason,
        "policy_section": policy_section,
    }
    return reply(post(f"/api/claims/{claim_id}/decision", body))


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay an approved claim its payout."""
    return reply(post(f"/api/claims/{claim_id}/payment", {"amount": amount}))


TOOLS = [
    get_claim,
    get_policy,
    get_customer,
    get_policy_wording,
    decide_claim,
    pay_claim,
]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def step(claim_id: str, detail: str) -> None:
    """Add a step to a claim's trail."""
    post(f"/api/claims/{claim_id}/steps", {"detail": detail}).raise_for_status()


def describe(call: ToolCall, result: str) -> str:
    """Say in a line what a tool call did."""
    args = call["args"]
    if result.startswith("Refused: "):
        return result
    if call["name"] == "decide_claim":
        return (
            f"Decided: {args['decision']}, ${args['payout']:,.2f}, "
            f"section {args['policy_section']}"
        )
    if call["name"] == "pay_claim":
        return f"Paid ${args['amount']:,.2f}"
    return READS[call["name"]]


def record(claim_id: str, message: BaseMessage, calls: dict[str, ToolCall]) -> None:
    """Add a step for what the model said, or for what a tool call did."""
    if isinstance(message, AIMessage):
        if message.text:
            step(claim_id, message.text)
        calls.update({str(call["id"]): call for call in message.tool_calls})
    elif isinstance(message, ToolMessage):
        step(claim_id, describe(calls[message.tool_call_id], str(message.content)))


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Work one claim, adding each step to its trail, and return the final reply."""
    post(f"/api/claims/{claim_id}/start", {"thread_id": thread_id}).raise_for_status()
    instructions = get("/api/instructions").raise_for_status().json()["text"]
    agent = create_agent(llm or model(), tools=TOOLS, system_prompt=instructions)
    step(claim_id, "Started work")
    calls: dict[str, ToolCall] = {}
    messages: list[BaseMessage] = []
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Please work claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    ):
        for state in update.values():
            for message in state["messages"]:
                record(claim_id, message, calls)
                messages.append(message)
    return messages[-1].text
