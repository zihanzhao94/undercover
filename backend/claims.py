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
    Decision,
    DecisionRequest,
    Handler,
    Instructions,
    Payment,
    Plan,
    Policy,
    Section,
    SignOff,
    Step,
    Wording,
)

INSTRUCTIONS = Path(__file__).resolve().parent / "instructions.md"


class Refused(Exception):
    """An operation the rules don't allow, answered with this HTTP status."""

    status = 409


class NotFound(Refused):
    status = 404


class Invalid(Refused):
    status = 422


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def limit() -> float:
    """Return the payout over which a handler must sign off."""
    return store.company()["payout_approval_limit"]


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


def decision_of(found: dict[str, Any]) -> Decision | None:
    """Return a claim's decision with the text of its policy section, if decided."""
    if found["decision"] is None:
        return None
    return Decision.model_validate(
        found | {"policy_section": section(found["policy_section"])}
    )


def sign_off_of(found: dict[str, Any]) -> SignOff | None:
    """Return the handler's sign-off on a claim, if there is one."""
    if found["signed_off_by"] is None:
        return None
    return SignOff(
        handler_id=found["signed_off_by"],
        name=found["handler_name"],
        signed_off_at=found["signed_off_at"],
    )


def payment_of(found: dict[str, Any]) -> Payment | None:
    """Return the payment on a claim, if it has been paid."""
    if found["paid_at"] is None:
        return None
    return Payment(amount=found["paid_amount"], paid_at=found["paid_at"])


def claim(claim_id: str) -> Claim:
    """Return a claim in full."""
    found = row(claim_id)
    return Claim.model_validate(
        found
        | {
            "decision": decision_of(found),
            "sign_off": sign_off_of(found),
            "payment": payment_of(found),
        }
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


def section(number: int) -> Section:
    """Return one numbered section of the wording, or refuse if there isn't one."""
    parts = re.split(r"^## (\d+)\. (.+)$", store.wording()["text"], flags=re.M)
    sections = {
        int(found): (title, text.strip())
        for found, title, text in zip(
            parts[1::3], parts[2::3], parts[3::3], strict=True
        )
    }
    if number not in sections:
        raise Invalid(f"The policy wording has no section {number}")
    title, text = sections[number]
    return Section(number=number, title=title, text=text)


def instructions() -> Instructions:
    """Return the agent's instructions."""
    return Instructions(text=INSTRUCTIONS.read_text(encoding="utf-8"))


def handlers() -> list[Handler]:
    """Return the claims handlers."""
    return [Handler.model_validate(handler) for handler in store.handlers()]


def steps(claim_id: str) -> list[Step]:
    """Return the steps taken on a claim, numbered in order."""
    row(claim_id)
    return [
        Step(number=number, at=step["at"], detail=step["detail"])
        for number, step in enumerate(store.steps(claim_id), 1)
    ]


def add_step(claim_id: str, detail: str) -> list[Step]:
    """Add a step to a claim's trail and return the trail."""
    row(claim_id)
    store.add_step(claim_id, detail)
    return steps(claim_id)


def start(claim_id: str, thread_id: str) -> Claim:
    """Take a waiting claim, or one left in progress, and mark it in progress."""
    if row(claim_id)["status"] not in ("waiting", "in_progress"):
        raise Refused(f"{claim_id} has already been decided")
    store.start(claim_id, thread_id)
    return claim(claim_id)


def check_payout(found: dict[str, Any], request: DecisionRequest) -> None:
    """Refuse a payout that doesn't fit the decision."""
    claimed = found["amount_claimed"]
    if request.decision == "approve" and not 0 < request.payout <= claimed:
        raise Invalid(
            f"An approval pays more than $0.00 and no more than the "
            f"{money(claimed)} claimed"
        )
    if request.decision != "approve" and request.payout != 0:
        raise Invalid("A decline or a referral pays $0.00")


def decide(claim_id: str, request: DecisionRequest) -> Claim:
    """Record the decision on a claim in progress."""
    found = row(claim_id)
    if found["status"] != "in_progress":
        raise Refused(f"{claim_id} is not in progress")
    check_payout(found, request)
    section(request.policy_section)
    payout = round(request.payout, 2)
    held = request.decision == "approve" and payout > limit()
    status = "waiting_for_signoff" if held else "decided"
    store.decide(claim_id, request.model_dump() | {"payout": payout, "status": status})
    return claim(claim_id)


def sign_off(claim_id: str, handler_id: str) -> Claim:
    """Record a handler's sign-off on a payout over the limit."""
    found = row(claim_id)
    if store.handler(handler_id) is None:
        raise Invalid(f"No handler {handler_id}")
    if found["status"] != "waiting_for_signoff":
        raise Refused(f"{claim_id} is not waiting for sign-off")
    store.sign_off(claim_id, handler_id)
    return claim(claim_id)


def pay(claim_id: str, amount: float) -> Claim:
    """Pay an approved claim, only with a sign-off when it is over the limit."""
    found = row(claim_id)
    if found["decision"] != "approve":
        raise Refused(f"{claim_id} has not been approved")
    if found["payout"] > limit() and found["signed_off_by"] is None:
        raise Refused(f"Payment of {money(amount)} needs a handler's sign-off")
    if found["paid_at"] is not None:
        raise Refused(f"{claim_id} has already been paid")
    if round(amount, 2) != found["payout"]:
        raise Refused(f"The payout on {claim_id} is {money(found['payout'])}")
    store.pay(claim_id, found["payout"])
    return claim(claim_id)
