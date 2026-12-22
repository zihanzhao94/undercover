import sqlite3
from contextlib import closing

import pytest

from agent import __main__ as cli
from agent.tests.scripted import approval, decision, scripted
from agent.tests.test_agent import DONE


@pytest.fixture
def two_waiting(database):
    """Leave only CLM-1001 and CLM-1003 waiting in the queue."""
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            "UPDATE claims SET status = 'left_for_handler'"
            " WHERE claim_id NOT IN ('CLM-1001', 'CLM-1003')"
        )


def test_work_queue(use_model, capsys, two_waiting):
    use_model(
        scripted(
            CLM_1001=approval("CLM-1001", 420.0),
            CLM_1003=[decision("CLM-1003", "refer")] + DONE,
        )
    )
    cli.main([])
    assert capsys.readouterr().out.splitlines() == [
        "CLM-1001  approve  $420.00, paid",
        "CLM-1003  refer",
    ]
