"""The agent's runs of the queue, each with its to-do list."""

import sqlite3
from collections import Counter

from fastapi import APIRouter, HTTPException

from backend.database import Database, now
from backend.models import (
    FinishRequest,
    Run,
    RunRequest,
    RunStatus,
    Status,
    Todo,
    TodosRequest,
    TodoState,
)

router = APIRouter()

INTERRUPTED = "The run was interrupted before it finished."

TODO_STATES: dict[Status, TodoState] = {
    "waiting": "to_do",
    "in_progress": "in_progress",
    "waiting_for_sign_off": "done",
    "decided": "done",
    "left_for_handler": "left_for_handler",
}

# How a claim ended, by its status and decision
OUTCOMES = {
    ("decided", "approve"): "approved and paid",
    ("decided", "decline"): "declined",
    ("decided", "refer"): "referred",
    ("waiting_for_sign_off", "approve"): "approved and waiting for sign-off",
    ("left_for_handler", None): "left for a handler",
}


def find_running(db: sqlite3.Connection, run_id: int) -> sqlite3.Row:
    """Return a run that hasn't finished, or raise a 404 or a 409."""
    run = db.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    if run is None:
        raise HTTPException(404, f"Run {run_id} not found")
    if run["status"] != "running":
        raise HTTPException(409, f"Run {run_id} has finished")
    return run


def find_todos(db: sqlite3.Connection, run_id: int) -> list[sqlite3.Row]:
    """Return a run's to-do list in order, with the status of each claim."""
    return db.execute(
        "SELECT todos.*, claims.status FROM todos JOIN claims USING (claim_id)"
        " WHERE run_id = ? ORDER BY position",
        (run_id,),
    ).fetchall()


def to_run(db: sqlite3.Connection, run_id: int) -> Run:
    """Build a run with its to-do list, each item's state taken from its claim."""
    row = db.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    todos = [
        Todo(
            claim_id=todo["claim_id"],
            note=todo["note"],
            state=TODO_STATES[todo["status"]],
        )
        for todo in find_todos(db, run_id)
    ]
    return Run(**dict(row), todos=todos)


def close_run(
    db: sqlite3.Connection, run_id: int, status: RunStatus, summary: str
) -> None:
    """Finish a run and put any claim it still has in progress back in the queue."""
    db.execute(
        "UPDATE runs SET status = ?, summary = ?, finished_at = ? WHERE run_id = ?",
        (status, summary, now(), run_id),
    )
    db.execute(
        "UPDATE claims SET status = 'waiting' WHERE status = 'in_progress'"
        " AND claim_id IN (SELECT claim_id FROM todos WHERE run_id = ?)",
        (run_id,),
    )


def close_interrupted_runs(db: sqlite3.Connection) -> None:
    """Close any run that stopped without finishing."""
    rows = db.execute("SELECT run_id FROM runs WHERE status = 'running'").fetchall()
    for run in rows:
        close_run(db, run["run_id"], "incomplete", INTERRUPTED)


def start_todo(db: sqlite3.Connection, run_id: int, claim_id: str) -> None:
    """Mark a claim on a run's list as started, if the run and its cap allow it."""
    run = find_running(db, run_id)
    started = {todo["claim_id"]: todo["started"] for todo in find_todos(db, run_id)}
    if claim_id not in started:
        raise HTTPException(409, f"Claim {claim_id} is not on the to-do list")
    cap = run["claim_cap"]
    if cap is not None and not started[claim_id] and sum(started.values()) >= cap:
        raise HTTPException(409, f"This run has already started {cap} claims, its cap")
    db.execute(
        "UPDATE todos SET started = 1 WHERE run_id = ? AND claim_id = ?",
        (run_id, claim_id),
    )


def find_missed(db: sqlite3.Connection, run_id: int, cap: int | None) -> list[str]:
    """Return the claims a run should still work: those on its list, then others that
    are waiting, as far as its cap has room for them."""
    todos = find_todos(db, run_id)
    unfinished = [
        todo["claim_id"]
        for todo in todos
        if todo["status"] in ("waiting", "in_progress")
    ]
    rows = db.execute(
        "SELECT claim_id FROM claims WHERE status = 'waiting' AND claim_id NOT IN"
        " (SELECT claim_id FROM todos WHERE run_id = ?) ORDER BY claim_id",
        (run_id,),
    )
    others = [row["claim_id"] for row in rows]
    return unfinished + (others if cap is None else others[: cap - len(todos)])


def count_outcomes(db: sqlite3.Connection, run_id: int) -> str:
    """Say how many of a run's claims were worked, and how they ended."""
    rows = db.execute(
        "SELECT status, decision FROM claim_view WHERE claim_id IN"
        " (SELECT claim_id FROM todos WHERE run_id = ?) ORDER BY claim_id",
        (run_id,),
    )
    ends = [(row["status"], row["decision"]) for row in rows]
    outcomes = Counter(OUTCOMES[end] for end in ends if end in OUTCOMES)
    counts = ", ".join(f"{count} {outcome}" for outcome, count in outcomes.items())
    return f"Claims worked: {outcomes.total()}" + (f" ({counts})." if counts else ".")


def list_problem(
    db: sqlite3.Connection, run: sqlite3.Row, claim_ids: list[str]
) -> str | None:
    """Say why a to-do list can't be saved, or return None if it can."""
    cap = run["claim_cap"]
    if cap is not None and len(claim_ids) > cap:
        return f"The list has {len(claim_ids)} claims, over this run's cap of {cap}"
    if len(set(claim_ids)) < len(claim_ids):
        return "The list has the same claim more than once"
    todos = find_todos(db, run["run_id"])
    started = {todo["claim_id"] for todo in todos if todo["started"]}
    if dropped := sorted(started - set(claim_ids)):
        return f"Already started, so keep on the list: {', '.join(dropped)}"
    rows = db.execute("SELECT claim_id FROM claims WHERE status = 'waiting'")
    allowed = {row["claim_id"] for row in rows} | {todo["claim_id"] for todo in todos}
    if unknown := [claim_id for claim_id in claim_ids if claim_id not in allowed]:
        return f"Not waiting in the queue: {', '.join(unknown)}"
    return None


@router.post("/api/recovery", operation_id="recover_claims")
def recover_claims(db: Database) -> list[str]:
    """Close an interrupted run and put claims left in progress back in the queue."""
    db.execute("BEGIN IMMEDIATE")
    rows = db.execute("SELECT claim_id FROM claims WHERE status = 'in_progress'")
    claim_ids = [row["claim_id"] for row in rows]
    close_interrupted_runs(db)
    db.execute("UPDATE claims SET status = 'waiting' WHERE status = 'in_progress'")
    return claim_ids


@router.post("/api/runs", operation_id="start_run")
def start_run(request: RunRequest, db: Database) -> Run:
    """Start a run of the queue, closing any run that was interrupted."""
    db.execute("BEGIN IMMEDIATE")
    close_interrupted_runs(db)
    row = db.execute(
        "INSERT INTO runs (claim_cap, status, started_at) VALUES (?, 'running', ?)"
        " RETURNING run_id",
        (request.claim_cap, now()),
    ).fetchone()
    return to_run(db, row["run_id"])


@router.put("/api/runs/{run_id}/todos", operation_id="save_todos")
def save_todos(run_id: int, request: TodosRequest, db: Database) -> Run:
    """Save a run's to-do list, in the order given, in place of the last one."""
    db.execute("BEGIN IMMEDIATE")
    run = find_running(db, run_id)
    if problem := list_problem(db, run, [todo.claim_id for todo in request.todos]):
        raise HTTPException(422, problem)
    started = {todo["claim_id"]: todo["started"] for todo in find_todos(db, run_id)}
    db.execute("DELETE FROM todos WHERE run_id = ?", (run_id,))
    db.executemany(
        "INSERT INTO todos VALUES (?, ?, ?, ?, ?)",
        [
            (run_id, position, todo.claim_id, todo.note, started.get(todo.claim_id, 0))
            for position, todo in enumerate(request.todos)
        ],
    )
    return to_run(db, run_id)


@router.get("/api/runs/{run_id}/missed", operation_id="list_missed_claims")
def list_missed_claims(run_id: int, db: Database) -> list[str]:
    """List the claims that a run should still work, as far as its cap allows."""
    run = find_running(db, run_id)
    return find_missed(db, run_id, run["claim_cap"])


@router.post("/api/runs/{run_id}/finish", operation_id="finish_run")
def finish_run(run_id: int, request: FinishRequest, db: Database) -> Run:
    """Finish a run, adding its counts and any missed claims to the summary."""
    db.execute("BEGIN IMMEDIATE")
    run = find_running(db, run_id)
    missed = find_missed(db, run_id, run["claim_cap"])
    summary = f"{count_outcomes(db, run_id)}\n{request.summary}"
    if missed:
        summary += f"\nStill waiting: {', '.join(missed)}."
    close_run(db, run_id, "incomplete" if missed else request.status, summary)
    return to_run(db, run_id)


@router.get("/api/runs/latest", operation_id="get_latest_run")
def get_latest_run(db: Database) -> Run | None:
    """Get the current run, or the last one, with its to-do list and summary."""
    row = db.execute("SELECT max(run_id) AS run_id FROM runs").fetchone()
    return None if row["run_id"] is None else to_run(db, row["run_id"])
