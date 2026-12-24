"""The tools of both agents, and the context each agent's tools read."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, TypedDict

from langchain.tools import BaseTool, ToolRuntime, tool

from agent import api


@dataclass
class ClaimContext:
    """The claim that a claim agent works, so that it can't reach any other."""

    claim_id: str
    policy_id: str
    customer_id: str


@dataclass
class RunContext:
    """The run that the queue agent leads, and how it has a claim worked."""

    run_id: int
    work: Callable[[str], str]


class TodoItem(TypedDict):
    """A claim to work, with a few words on why it has its place in the list."""

    claim_id: str
    note: str


def to_json(answer: Any) -> str:
    """Write the backend's answer as text, since LangChain sends an empty list blank."""
    return json.dumps(answer, ensure_ascii=False, separators=(",", ":"))


def show_run(run: Any) -> str:
    """Describe a run's cap and its to-do list, one line for each claim."""
    cap = f"a cap of {run['claim_cap']} claims" if run["claim_cap"] else "no cap"
    todos = [f"{t['claim_id']}  {t['state']}  {t['note']}" for t in run["todos"]]
    heading = f"To-do list for this run, which has {cap}:"
    return "\n".join([heading, *(todos or ["Nothing on it yet"])])


@tool
def get_claim(runtime: ToolRuntime[ClaimContext]) -> str:
    """Get your claim in full: the story, the items claimed and the documents."""
    return to_json(api.get_claim(runtime.context.claim_id))


@tool
def get_policy(runtime: ToolRuntime[ClaimContext]) -> str:
    """Get the claim's policy: the plan, add-ons, purchase date, trip and travelers."""
    return to_json(api.get_policy(runtime.context.policy_id))


@tool
def get_claim_history(runtime: ToolRuntime[ClaimContext]) -> str:
    """Get the customer's earlier claims, with the outcome and the amount paid."""
    return to_json(api.get_claim_history(runtime.context.customer_id))


@tool
def list_sections() -> str:
    """List the sections of the policy wording and the claims manual, with topics."""
    return to_json(api.list_sections())


@tool
def get_section(document: Literal["wording", "manual"], number: int) -> str:
    """Get one section of the policy wording or the claims manual in full."""
    return to_json(api.get_section(document, number))


@tool
def record_decision(
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    section: str,
    reason: str,
    runtime: ToolRuntime[ClaimContext],
) -> str:
    """Record your decision; an approval over the limit waits for sign-off."""
    claim_id = runtime.context.claim_id
    return to_json(api.record_decision(claim_id, decision, payout, section, reason))


@tool
def pay_claim(amount: float, runtime: ToolRuntime[ClaimContext]) -> str:
    """Pay your approved claim its payout, unless it needs a handler's sign-off."""
    return to_json(api.pay_claim(runtime.context.claim_id, amount))


@tool
def list_claims() -> str:
    """List the claims waiting in the queue, then this run's to-do list and cap."""
    claims = [
        f"{c['claim_id']}  submitted {c['submitted_on']}  {c['claim_type']}"
        f"  ${c['amount_claimed']:,.2f}  {c['summary']}"
        for c in api.list_claims()
        if c["status"] == "waiting"
    ]
    heading = f"Claims waiting: {len(claims)}"
    return "\n".join([heading, *claims, "", show_run(api.get_latest_run())])


@tool
def save_todos(todos: list[TodoItem], runtime: ToolRuntime[RunContext]) -> str:
    """Save the whole to-do list, in the order you will work it."""
    return show_run(api.save_todos(runtime.context.run_id, todos))


@tool
def work_claim(claim_id: str, runtime: ToolRuntime[RunContext]) -> str:
    """Give one claim on the to-do list to a new agent, and hear how it went."""
    return runtime.context.work(claim_id)


CLAIM_TOOLS: list[BaseTool] = [
    get_claim,
    get_policy,
    get_claim_history,
    list_sections,
    get_section,
    record_decision,
    pay_claim,
]
QUEUE_TOOLS: list[BaseTool] = [list_claims, save_todos, work_claim]
