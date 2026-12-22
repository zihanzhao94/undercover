"""The UnderCover Agent, working one claim."""

import json
import os
import uuid
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
)
from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import SecretStr

from agent.backend import (
    call_backend,
    fail_claim,
    get_claim,
    pay_claim,
    record_step,
    start_claim,
)
from agent.tools import TOOLS

load_dotenv(override=True)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
MAX_MODEL_CALLS = 30


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or DeepSeek V4.1 Flash by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        timeout=120,
        max_retries=0,  # the middleware retries instead
    )


def safeguards(max_calls: int) -> list[AgentMiddleware[Any, Any]]:
    """Return middleware that retries model calls and stops an agent that loops."""
    return [
        ModelRetryMiddleware(max_retries=3, initial_delay=2, on_failure="error"),
        ModelCallLimitMiddleware(run_limit=max_calls, exit_behavior="error"),
    ]


def describe(error: Exception) -> str:
    """Put an error on one line of a readable length."""
    return " ".join(f"{type(error).__name__}: {error}".split())[:300]


def steps(message: AnyMessage) -> list[tuple[str, str]]:
    """Turn one message from the agent's run into steps for the dashboard."""
    if isinstance(message, ToolMessage):
        if message.name == "get_section" and message.text.startswith("{"):
            return [("section_read", message.text)]
        return [("tool_result", f"{message.name}: {message.text}")]
    found = []
    if message.text:
        found.append(("message", message.text))
    if isinstance(message, AIMessage):
        for call in message.tool_calls:
            args = ", ".join(f"{k}={json.dumps(v)}" for k, v in call["args"].items())
            found.append(("tool_call", f"{call['name']}({args})"))
    return found


def work(claim_id: str, thread_id: str) -> None:
    """Work a claim with a new agent, recording each step as it happens."""
    agent = create_agent(
        model(),
        tools=TOOLS,
        system_prompt=call_backend("GET", "/api/instructions")["claim"],
        middleware=safeguards(MAX_MODEL_CALLS),
        checkpointer=InMemorySaver(),
    )
    seen = 1
    for state in agent.stream(
        {"messages": [{"role": "user", "content": f"Claim {claim_id}"}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="values",
    ):
        for message in state["messages"][seen:]:
            for kind, content in steps(message):
                record_step(claim_id, kind, content)
        seen = len(state["messages"])


def run(claim_id: str, thread_id: str, run_id: int | None = None) -> str:
    """Work one claim from a clean start and say in one line how it went."""
    start_claim(claim_id, thread_id, run_id)
    problem = None
    try:
        work(claim_id, thread_id)
    except Exception as error:  # whatever went wrong, the claim mustn't get stuck
        problem = describe(error)

    claim = get_claim(claim_id)
    if claim["status"] == "in_progress":
        problem = problem or "The agent stopped without a decision"
        claim = fail_claim(claim_id, thread_id, problem)
        waiting = claim["status"] == "waiting"
        outcome = "failed, back in the queue" if waiting else "left for a handler"
        return f"{claim_id}  {outcome}: {problem}"

    if problem:
        record_step(claim_id, "error", problem)
    decision = claim["decision"]
    if decision["decision"] != "approve":
        return f"{claim_id}  {decision['decision']}"
    line = f"{claim_id}  approve  ${decision['payout']:,.2f}"
    if claim["status"] == "waiting_for_sign_off":
        return f"{line}, waiting for sign-off"
    if claim["payment"] is None:
        pay_claim(claim_id, decision["payout"])
    return f"{line}, paid"


def recover() -> None:
    """Put right what an interrupted run left: claims in progress, unpaid approvals."""
    call_backend("POST", "/api/recovery")
    for claim in call_backend("GET", "/api/claims"):
        approved = claim["status"] == "decided" and claim["decision"] == "approve"
        if approved and not claim["paid"]:
            pay_claim(claim["claim_id"], claim["payout"])


def work_one(claim_id: str) -> None:
    """Work the claim named, with a second try if the first one fails."""
    recover()
    try:
        print(run(claim_id, str(uuid.uuid4())), flush=True)
        if get_claim(claim_id)["status"] == "waiting":
            print(run(claim_id, str(uuid.uuid4())), flush=True)
    except KeyboardInterrupt:
        call_backend("POST", "/api/recovery")
        raise


def work_queue() -> None:
    """Work every waiting claim in queue order, printing how each one went."""
    recover()
    for claim in call_backend("GET", "/api/claims"):
        if claim["status"] == "waiting":
            print(run(claim["claim_id"], str(uuid.uuid4())), flush=True)
