"""The claims: what can be read, and the rules for changing them."""

import re
from pathlib import Path
from typing import Any

from backend import store
from backend.models import (
    AddOn,
    Claim,
    ClaimSummary,
    Customer,
    Handler,
    Instructions,
    Plan,
    Policy,
    Wording,
)

INSTRUCTIONS = Path(__file__).resolve().parent / "instructions.md"


class Refused(Exception):
    """An operation the rules don't allow, answered with this HTTP status."""

    status = 409


class NotFound(Refused):
    status = 404


def row(claim_id: str) -> dict[str, Any]:
    """Return a claim's row, or refuse if there is no such claim."""
    found = store.claim(claim_id)
    if found is None:
        raise NotFound(f"No claim {claim_id}")
    return found


def summary(claim: dict[str, Any]) -> ClaimSummary:
    """Return a claim as one line of the queue."""
    return ClaimSummary.model_validate(claim | {"paid": claim["paid_at"] is not None})


def queue() -> list[ClaimSummary]:
    """Return the queue in order."""
    return [summary(claim) for claim in store.queue()]


def claim(claim_id: str) -> Claim:
    """Return a claim in full."""
    found = row(claim_id)
    return Claim.model_validate(
        found | {"decision": None, "sign_off": None, "payment": None}
    )


def policy(claim_id: str) -> Policy:
    """Return the policy a claim is made on, with its plan and add-ons."""
    found = store.policy(row(claim_id)["policy_id"])
    add_ons = [
        AddOn.model_validate({"electronics_per_item_limit": None} | add_on)
        for add_on in store.add_ons(found["add_ons"])
    ]
    plan = Plan.model_validate(store.plan(found["plan"]))
    return Policy.model_validate(found | {"plan": plan, "add_ons": add_ons})


def customer(claim_id: str) -> Customer:
    """Return the customer who made a claim, with their earlier claims."""
    return Customer.model_validate(store.customer(row(claim_id)["customer_id"]))


def wording() -> Wording:
    """Return the policy wording."""
    return Wording.model_validate(store.wording())


def sections() -> dict[int, tuple[str, str]]:
    """Split the wording into its numbered sections: number to title and text."""
    parts = re.split(r"^## (\d+)\. (.+)$", store.wording()["text"], flags=re.M)
    return {
        int(number): (title, text.strip())
        for number, title, text in zip(
            parts[1::3], parts[2::3], parts[3::3], strict=True
        )
    }


def instructions() -> Instructions:
    """Return the agent's instructions."""
    return Instructions(text=INSTRUCTIONS.read_text(encoding="utf-8"))


def handlers() -> list[Handler]:
    """Return the claims handlers."""
    return [Handler.model_validate(handler) for handler in store.handlers()]
