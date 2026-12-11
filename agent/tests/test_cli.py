import pytest

import agent.__main__ as cli
from agent import main


@pytest.fixture
def worked(monkeypatch):
    """Record the claims the command line works, without running a model."""
    claim_ids = []
    monkeypatch.setattr(
        cli, "run", lambda claim_id, thread_id: claim_ids.append(claim_id)
    )
    return claim_ids


def test_no_argument_works_the_waiting_claims_in_queue_order(worked, capsys):
    main.post("/api/claims/CLM-1002/start", {"thread_id": "t1"})
    cli.main([])
    assert len(worked) == 24
    assert worked[:3] == ["CLM-1001", "CLM-1003", "CLM-1004"]
    assert worked[-1] == "CLM-1025"
    assert "CLM-1001: no decision, still in progress" in capsys.readouterr().out


def test_a_claim_id_works_that_claim(worked):
    cli.main(["CLM-1007"])
    assert worked == ["CLM-1007"]


def test_an_unknown_claim(worked):
    with pytest.raises(SystemExit, match="No claim CLM-9999"):
        cli.main(["CLM-9999"])
    assert worked == []


def test_line():
    main.post("/api/claims/CLM-1010/start", {"thread_id": "t1"})
    body = {
        "decision": "approve",
        "payout": 1300.0,
        "reason": "Covered.",
        "policy_section": 7,
    }
    claim = main.post("/api/claims/CLM-1010/decision", body).json()
    assert cli.line(claim) == (
        "CLM-1010: approve, $1,300.00, waiting for sign-off. Covered."
    )


def test_work_says_how_the_claim_stands(worked):
    assert cli.work("CLM-1001") == "CLM-1001: no decision, still in progress"
    assert worked == ["CLM-1001"]
