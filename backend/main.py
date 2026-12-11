"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from backend import claims, store
from backend.models import (
    Claim,
    ClaimSummary,
    Customer,
    Handler,
    Instructions,
    Policy,
    Wording,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Build the database from data/ if there isn't one yet."""
    if not store.path().exists():
        store.seed()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


@app.exception_handler(claims.Refused)
async def refused(_: Request, error: claims.Refused) -> JSONResponse:
    """Answer a refused operation with its status and reason."""
    return JSONResponse(status_code=error.status, content={"detail": str(error)})


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List the claims queue in order, with where each claim stands."""
    return claims.queue()


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Read a claim in full: the story, the items, the documents and any decision."""
    return claims.claim(claim_id)


@app.get("/api/claims/{claim_id}/policy", operation_id="get_claim_policy")
def get_claim_policy(claim_id: str) -> Policy:
    """Read the policy a claim is made on, with its plan's limits and its add-ons."""
    return claims.policy(claim_id)


@app.get("/api/claims/{claim_id}/customer", operation_id="get_claim_customer")
def get_claim_customer(claim_id: str) -> Customer:
    """Read the customer who made a claim, with their earlier claims."""
    return claims.customer(claim_id)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Wording:
    """Read the policy wording, the contract with the customer."""
    return claims.wording()


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Instructions:
    """Read the agent's instructions."""
    return claims.instructions()


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    return claims.handlers()
