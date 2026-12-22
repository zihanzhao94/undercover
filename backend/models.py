"""The shapes of the backend's requests and responses."""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

Status = Literal[
    "waiting", "in_progress", "waiting_for_sign_off", "decided", "left_for_handler"
]
DecisionKind = Literal["approve", "decline", "refer"]
StepKind = Literal["tool_call", "tool_result", "section_read", "message", "error"]
RunStatus = Literal["running", "completed", "incomplete"]
TodoState = Literal["to_do", "in_progress", "done", "left_for_handler"]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Decision(BaseModel):
    decision: DecisionKind
    payout: float
    section: str
    reason: str
    decided_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str
    signed_off_by: str | None


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    amount_claimed: float
    submitted_on: str
    status: Status
    decision: DecisionKind | None
    payout: float | None
    paid: bool


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    customer_name: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    amount_claimed: float
    documents: list[Document]
    status: Status
    thread_id: str | None
    decision: Decision | None
    payment: Payment | None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    plan: str
    add_ons: list[str]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


class Step(BaseModel):
    step_id: int
    thread_id: str
    kind: StepKind
    content: str
    created_at: str


class SectionSummary(BaseModel):
    document: str
    number: int
    title: str
    topics: list[str]


class Section(BaseModel):
    document: str
    number: int
    title: str
    text: str


class Instructions(BaseModel):
    queue: str
    claim: str


class Todo(BaseModel):
    claim_id: str
    note: str
    state: TodoState


class Run(BaseModel):
    run_id: int
    claim_cap: int | None
    status: RunStatus
    started_at: str
    finished_at: str | None
    summary: str | None
    todos: list[Todo]


class StartRequest(BaseModel):
    thread_id: str = Field(min_length=1)
    run_id: int | None = Field(description="Null when the claim is run by name")


class StepRequest(BaseModel):
    kind: StepKind
    content: str = Field(min_length=1)
    request_id: str = Field(
        min_length=1, description="Sending the same id again records nothing new"
    )


class FailureRequest(BaseModel):
    reason: str = Field(min_length=1)


class RunRequest(BaseModel):
    claim_cap: int | None = Field(ge=1, description="Null for no cap")


class TodoRequest(BaseModel):
    claim_id: str
    note: str = Field(description="A few words on why the claim is here in the list")


class TodosRequest(BaseModel):
    todos: list[TodoRequest] = Field(min_length=1)


class FinishRequest(BaseModel):
    status: Literal["completed", "incomplete"]
    summary: str = Field(min_length=1)


class DecisionRequest(BaseModel):
    decision: DecisionKind
    payout: float = Field(
        ge=0, description="In US dollars, 0 for a decline or referral"
    )
    section: str = Field(
        min_length=1, description="The section of the wording or manual relied on"
    )
    reason: str = Field(
        min_length=1, description="Two or three sentences explaining the decision"
    )

    @model_validator(mode="after")
    def check_payout(self) -> Self:
        """An approval pays something, and a decline or referral pays nothing."""
        if self.decision == "approve" and self.payout == 0:
            raise ValueError("An approval needs a payout above zero")
        if self.decision != "approve" and self.payout != 0:
            raise ValueError("A decline or a referral has a payout of zero")
        return self


class PaymentRequest(BaseModel):
    amount: float = Field(gt=0, description="The approved payout in US dollars")


class SignOffRequest(BaseModel):
    handler_id: str
