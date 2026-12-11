"""The UnderCover database: SQLite, built from the business data in data/."""

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parent.parent / "data"
JSON_COLUMNS = {
    "items",
    "documents",
    "address",
    "previous_claims",
    "add_ons",
    "trip",
    "travelers",
    "data",
}

SCHEMA = """
DROP TABLE IF EXISTS steps;
DROP TABLE IF EXISTS claims;
DROP TABLE IF EXISTS policies;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS plans;
DROP TABLE IF EXISTS add_ons;
DROP TABLE IF EXISTS handlers;
DROP TABLE IF EXISTS company;
DROP TABLE IF EXISTS wording;

CREATE TABLE company (data TEXT NOT NULL);
CREATE TABLE wording (version TEXT NOT NULL, text TEXT NOT NULL);
CREATE TABLE plans (plan TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE add_ons (add_on TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE handlers (
    handler_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    email TEXT NOT NULL,
    can_approve_over_limit INTEGER NOT NULL
);
CREATE TABLE customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    date_of_birth TEXT NOT NULL,
    address TEXT NOT NULL,
    customer_since TEXT NOT NULL,
    previous_claims TEXT NOT NULL
);
CREATE TABLE policies (
    policy_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers,
    plan TEXT NOT NULL REFERENCES plans,
    add_ons TEXT NOT NULL,
    purchased_on TEXT NOT NULL,
    sold_through TEXT NOT NULL,
    trip TEXT NOT NULL,
    travelers TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE claims (
    claim_id TEXT PRIMARY KEY,
    position INTEGER NOT NULL,
    policy_id TEXT NOT NULL REFERENCES policies,
    customer_id TEXT NOT NULL REFERENCES customers,
    claim_type TEXT NOT NULL,
    submitted_on TEXT NOT NULL,
    incident_date TEXT NOT NULL,
    incident_location TEXT NOT NULL,
    summary TEXT NOT NULL,
    story TEXT NOT NULL,
    items TEXT NOT NULL,
    amount_claimed REAL NOT NULL,
    documents TEXT NOT NULL,
    status TEXT NOT NULL,
    thread_id TEXT,
    decision TEXT,
    payout REAL,
    reason TEXT,
    policy_section INTEGER,
    decided_at TEXT,
    signed_off_by TEXT REFERENCES handlers,
    signed_off_at TEXT,
    paid_amount REAL,
    paid_at TEXT
);
CREATE TABLE steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL REFERENCES claims,
    at TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""

INSERT_HANDLER = """INSERT INTO handlers
VALUES (:handler_id, :name, :role, :email, :can_approve_over_limit)"""
INSERT_CUSTOMER = """INSERT INTO customers
VALUES (:customer_id, :name, :email, :phone, :date_of_birth, :address,
        :customer_since, :previous_claims)"""
INSERT_POLICY = """INSERT INTO policies
VALUES (:policy_id, :customer_id, :plan, :add_ons, :purchased_on, :sold_through,
        :trip, :travelers, :status)"""
INSERT_CLAIM = """INSERT INTO claims (claim_id, position, policy_id, customer_id,
    claim_type, submitted_on, incident_date, incident_location, summary, story,
    items, amount_claimed, documents, status)
VALUES (:claim_id, :position, :policy_id, :customer_id, :claim_type, :submitted_on,
        :incident_date, :incident_location, :summary, :story, :items,
        :amount_claimed, :documents, 'waiting')"""

CLAIM = """SELECT claims.*, customers.name AS customer_name,
    handlers.name AS handler_name
FROM claims
JOIN customers USING (customer_id)
LEFT JOIN handlers ON handlers.handler_id = claims.signed_off_by
WHERE claim_id = ?"""
QUEUE = """SELECT claims.*, customers.name AS customer_name,
    handlers.name AS handler_name
FROM claims
JOIN customers USING (customer_id)
LEFT JOIN handlers ON handlers.handler_id = claims.signed_off_by
ORDER BY position"""


def path() -> Path:
    """Return the database file: UNDERCOVER_DB, or undercover.db."""
    return Path(os.getenv("UNDERCOVER_DB", "undercover.db"))


def now() -> str:
    """Return the time now in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    """Open the database for one transaction, committed if nothing goes wrong."""
    with closing(sqlite3.connect(path())) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def record(row: sqlite3.Row) -> dict[str, Any]:
    """Turn a row into a dict, decoding the columns stored as JSON."""
    values = dict(zip(row.keys(), row, strict=True))
    return {
        key: json.loads(value) if key in JSON_COLUMNS else value
        for key, value in values.items()
    }


def encode(row: dict[str, Any]) -> dict[str, Any]:
    """Store lists and dicts as JSON text."""
    return {
        key: json.dumps(value) if isinstance(value, list | dict) else value
        for key, value in row.items()
    }


def load(name: str) -> Any:
    """Read one JSON file from data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def seed() -> dict[str, int]:
    """Rebuild the database from data/ and return how many of each record it holds."""
    company = load("company.json")
    plans = load("plans.json")
    handlers = load("handlers.json")
    customers = load("customers.json")
    policies = load("policies.json")
    claims = load("claims.json")
    wording = (DATA / "policy_wording.md").read_text(encoding="utf-8")
    deductible = {"deductible_applies_to": plans["deductible_applies_to"]}
    with database() as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO company VALUES (?)", [json.dumps(company)])
        db.execute(
            "INSERT INTO wording VALUES (?, ?)",
            [company["policy_wording_version"], wording],
        )
        db.executemany(
            "INSERT INTO plans VALUES (?, ?)",
            [[plan["plan"], json.dumps(plan | deductible)] for plan in plans["plans"]],
        )
        db.executemany(
            "INSERT INTO add_ons VALUES (?, ?)",
            [[add_on["add_on"], json.dumps(add_on)] for add_on in plans["add_ons"]],
        )
        db.executemany(INSERT_HANDLER, handlers)
        db.executemany(INSERT_CUSTOMER, map(encode, customers))
        db.executemany(INSERT_POLICY, map(encode, policies))
        db.executemany(
            INSERT_CLAIM,
            [encode(claim | {"position": n}) for n, claim in enumerate(claims, 1)],
        )
    return {
        "claims": len(claims),
        "policies": len(policies),
        "customers": len(customers),
        "plans": len(plans["plans"]),
        "handlers": len(handlers),
    }


def one(sql: str, *params: object) -> dict[str, Any] | None:
    """Run a query and return its first row, or None."""
    with database() as db:
        row = db.execute(sql, params).fetchone()
    return None if row is None else record(row)


def many(sql: str, *params: object) -> list[dict[str, Any]]:
    """Run a query and return every row."""
    with database() as db:
        return [record(row) for row in db.execute(sql, params)]


def claim(claim_id: str) -> dict[str, Any] | None:
    """Return a claim with its customer's name and any handler's name."""
    return one(CLAIM, claim_id)


def queue() -> list[dict[str, Any]]:
    """Return every claim in queue order."""
    return many(QUEUE)


def policy(policy_id: str) -> dict[str, Any]:
    """Return a policy."""
    return many("SELECT * FROM policies WHERE policy_id = ?", policy_id)[0]


def plan(name: str) -> dict[str, Any]:
    """Return a plan's limits."""
    return many("SELECT data FROM plans WHERE plan = ?", name)[0]["data"]


def add_ons(names: list[str]) -> list[dict[str, Any]]:
    """Return the add-ons named, in the order given."""
    rows = {row["add_on"]: row["data"] for row in many("SELECT * FROM add_ons")}
    return [rows[name] for name in names]


def customer(customer_id: str) -> dict[str, Any]:
    """Return a customer with their earlier claims."""
    return many("SELECT * FROM customers WHERE customer_id = ?", customer_id)[0]


def company() -> dict[str, Any]:
    """Return the company's settings."""
    return many("SELECT data FROM company")[0]["data"]


def wording() -> dict[str, Any]:
    """Return the policy wording and its version."""
    return many("SELECT * FROM wording")[0]


def handlers() -> list[dict[str, Any]]:
    """Return the claims handlers."""
    return many("SELECT * FROM handlers ORDER BY handler_id")


def handler(handler_id: str) -> dict[str, Any] | None:
    """Return one handler, or None."""
    return one("SELECT * FROM handlers WHERE handler_id = ?", handler_id)


def execute(sql: str, *params: object) -> None:
    """Run one change in its own transaction."""
    with database() as db:
        db.execute(sql, params)


def start(claim_id: str, thread_id: str) -> None:
    """Mark a claim in progress on a thread."""
    execute(
        "UPDATE claims SET status = 'in_progress', thread_id = ? WHERE claim_id = ?",
        thread_id,
        claim_id,
    )


def decide(claim_id: str, decision: dict[str, Any]) -> None:
    """Record a decision and the state it leaves the claim in."""
    with database() as db:
        db.execute(
            """UPDATE claims SET status = :status, decision = :decision,
                payout = :payout, reason = :reason, policy_section = :policy_section,
                decided_at = :decided_at
            WHERE claim_id = :claim_id""",
            decision | {"claim_id": claim_id, "decided_at": now()},
        )


def sign_off(claim_id: str, handler_id: str) -> None:
    """Record a handler's sign-off, which decides the claim."""
    execute(
        """UPDATE claims SET status = 'decided', signed_off_by = ?, signed_off_at = ?
        WHERE claim_id = ?""",
        handler_id,
        now(),
        claim_id,
    )


def pay(claim_id: str, amount: float) -> None:
    """Record a payment."""
    execute(
        "UPDATE claims SET paid_amount = ?, paid_at = ? WHERE claim_id = ?",
        amount,
        now(),
        claim_id,
    )


def add_step(claim_id: str, detail: str) -> None:
    """Add a step to a claim's trail."""
    execute(
        "INSERT INTO steps (claim_id, at, detail) VALUES (?, ?, ?)",
        claim_id,
        now(),
        detail,
    )


def steps(claim_id: str) -> list[dict[str, Any]]:
    """Return a claim's steps in the order they were taken."""
    return many(
        "SELECT at, detail FROM steps WHERE claim_id = ? ORDER BY step_id", claim_id
    )
