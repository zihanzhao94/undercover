"""Work the claims queue with the UnderCover Agent.

uv run -m agent works every waiting claim in queue order.
uv run -m agent CLM-1001 works one claim.
"""

import sys
import uuid
from http import HTTPStatus
from typing import Any

from agent.main import get, run


def line(claim: dict[str, Any]) -> str:
    """Say in a line how a claim stands."""
    decision = claim["decision"]
    if decision is None:
        return f"{claim['claim_id']}: no decision, still in progress"
    held = ", waiting for sign-off" if claim["status"] == "waiting_for_signoff" else ""
    return (
        f"{claim['claim_id']}: {decision['decision']}, ${decision['payout']:,.2f}"
        f"{held}. {decision['reason']}"
    )


def work(claim_id: str) -> str:
    """Run the agent on one claim and say how it stands."""
    run(claim_id, f"{claim_id}-{uuid.uuid4().hex[:8]}")
    return line(get(f"/api/claims/{claim_id}").json())


def main(args: list[str]) -> None:
    """Work the claim named, or every waiting claim in queue order."""
    if args:
        response = get(f"/api/claims/{args[0]}")
        if response.status_code == HTTPStatus.NOT_FOUND:
            sys.exit(response.json()["detail"])
        claim_ids = [args[0]]
    else:
        queue = get("/api/claims").json()
        claim_ids = [
            claim["claim_id"] for claim in queue if claim["status"] == "waiting"
        ]
    for claim_id in claim_ids:
        print(work(claim_id), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
