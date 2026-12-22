"""A model that follows a script, and helpers to write one."""

import re
from collections.abc import Iterable, Iterator
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedModel(BaseChatModel):
    """Replies from the script for the claim it's given, or raises its exceptions.

    A second try at a claim carries on where the script for the first one stopped.
    The prompts it was sent are kept by claim, and an agent with no claim is "queue".
    """

    scripts: dict[str, Iterator[Any]]
    prompts: dict[str, list[list[BaseMessage]]]

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        found = re.search(r"CLM-\d+", messages[1].text)
        key = found.group() if found else "queue"
        self.prompts.setdefault(key, []).append(messages)
        reply = next(self.scripts[key], AssertionError(f"No reply left for {key}"))
        if isinstance(reply, Exception):
            raise reply
        # A copy, because a script can use a message twice and each needs its own id
        message = reply.model_copy(deep=True)
        return ChatResult(generations=[ChatGeneration(message=message)])


def scripted(**scripts: Iterable[Any]) -> ScriptedModel:
    """Build a model from scripts named like CLM_1001 or queue."""
    return ScriptedModel(
        scripts={name.replace("_", "-"): iter(s) for name, s in scripts.items()},
        prompts={},
    )


def call(name: str, text: str = "", **args: Any) -> AIMessage:
    """Build a message that calls one tool."""
    return calls((name, args), text=text)


def calls(*tools: tuple[str, dict[str, Any]], text: str = "") -> AIMessage:
    """Build a message that calls several tools at once."""
    return AIMessage(
        content=text,
        tool_calls=[
            {"name": name, "args": args, "id": f"call-{index}"}
            for index, (name, args) in enumerate(tools)
        ],
    )


def decision(claim_id: str, kind: str, payout: float = 0) -> AIMessage:
    """Build a message that records a decision."""
    return call(
        "record_decision",
        claim_id=claim_id,
        decision=kind,
        payout=payout,
        section="Policy wording, section 3, Trip Delay",
        reason="The delay was covered.",
    )


def approval(claim_id: str, payout: float) -> list[AIMessage]:
    """Build a script that approves a claim and pays it."""
    return [
        call("get_claim", claim_id=claim_id),
        decision(claim_id, "approve", payout),
        call("pay_claim", claim_id=claim_id, amount=payout),
        AIMessage(content="Approved."),
    ]
