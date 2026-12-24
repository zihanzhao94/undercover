"""The harness: builds and runs an agent, and looks after what happens around it."""

import json
import os
from collections.abc import Callable
from typing import Any, NotRequired, cast

from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolErrorMiddleware,
    hook_config,
)
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langgraph.runtime import Runtime
from langgraph.types import Command
from pydantic import SecretStr

from agent import api
from agent.tools import CLAIM_TOOLS, QUEUE_TOOLS, ClaimContext, RunContext

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
MAX_CLAIM_CALLS = 30
MAX_REMINDERS = 3
ONE_TOOL_AT_A_TIME: RunnableConfig = {"max_concurrency": 1}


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


def refusal(error: Exception, _: ToolCallRequest) -> str | None:
    """Tell the model why the backend refused, and let any other error through."""
    if isinstance(error, api.BackendError):
        return f"Refused with status {error}"
    return None


class RecordSteps(AgentMiddleware[AgentState[Any], ClaimContext]):
    """Records each message, tool call and result on the claim as it happens."""

    def after_model(
        self, state: AgentState[Any], runtime: Runtime[ClaimContext]
    ) -> None:
        """Record what the model said and the tools it called."""
        claim_id = runtime.context.claim_id
        message = state["messages"][-1]
        if message.text:
            api.record_step(claim_id, "message", message.text)
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                args = ", ".join(
                    f"{name}={json.dumps(arg)}" for name, arg in call["args"].items()
                )
                api.record_step(claim_id, "tool_call", f"{call['name']}({args})")

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]],
    ) -> ToolMessage | Command[Any]:
        """Record what a tool answered, or the section it read."""
        result = handler(request)
        if isinstance(result, ToolMessage):
            read = result.name == "get_section" and result.status == "success"
            kind = "section_read" if read else "tool_result"
            content = result.text if read else f"{result.name}: {result.text}"
            context = cast(ClaimContext, request.runtime.context)
            api.record_step(context.claim_id, kind, content)
        return result


class ReminderState(AgentState[Any]):
    """The claims the queue agent was last reminded of, and how many times."""

    missed: NotRequired[list[str]]
    reminders: NotRequired[int]


class RemindOfMissedClaims(AgentMiddleware[ReminderState, RunContext]):
    """Sends the queue agent back when it finishes with claims it should still work."""

    state_schema = ReminderState

    @hook_config(can_jump_to=["model"])
    def after_agent(
        self, state: ReminderState, runtime: Runtime[RunContext]
    ) -> dict[str, Any] | None:
        """Remind the agent of missed claims, until it makes no progress on them."""
        missed = api.list_missed_claims(runtime.context.run_id)
        same = missed == state.get("missed")
        reminders = state.get("reminders", 0) + 1 if same else 1
        if not missed or reminders > MAX_REMINDERS:
            return None
        reminder = (
            f"You haven't finished. Still to work: {', '.join(missed)}. Add any that"
            " aren't on the to-do list, work them, then give your summary again."
        )
        return {
            "missed": missed,
            "reminders": reminders,
            "messages": [HumanMessage(reminder)],
            "jump_to": "model",
        }


def safeguards(max_calls: int) -> list[AgentMiddleware[Any, Any]]:
    """Return middleware that retries model calls, stops an agent that loops, and
    lets the model put right what the backend refuses."""
    return [
        ModelRetryMiddleware(max_retries=3, initial_delay=2, on_failure="error"),
        ModelCallLimitMiddleware(run_limit=max_calls, exit_behavior="error"),
        ToolErrorMiddleware(refusal),
    ]


def run_claim_agent(context: ClaimContext) -> None:
    """Have a new agent work one claim until it stops."""
    agent = create_agent(
        model(),
        tools=CLAIM_TOOLS,
        system_prompt=api.get_instructions()["claim"],
        middleware=[RecordSteps(), *safeguards(MAX_CLAIM_CALLS)],
        context_schema=ClaimContext,
    )
    task = HumanMessage(f"Claim {context.claim_id}")
    agent.invoke({"messages": [task]}, ONE_TOOL_AT_A_TIME, context=context)


def run_queue_agent(context: RunContext, claim_count: int) -> str:
    """Have a new agent lead a run of the queue, and return its summary."""
    agent = create_agent(
        model(),
        tools=QUEUE_TOOLS,
        system_prompt=api.get_instructions()["queue"],
        middleware=[RemindOfMissedClaims(), *safeguards(20 + 5 * claim_count)],
        context_schema=RunContext,
    )
    task = HumanMessage(f"Run the queue. This run can work {claim_count} claims.")
    state = agent.invoke({"messages": [task]}, ONE_TOOL_AT_A_TIME, context=context)
    return state["messages"][-1].text or "The agent gave no summary."
