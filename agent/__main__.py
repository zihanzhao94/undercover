"""Work claims with the UnderCover Agent: uv run -m agent [CLM-1001 | --cap 5]"""

import argparse
import sys

import httpx
from dotenv import load_dotenv

from agent.api import BackendError
from agent.work import work_named_claim, work_queue


def at_least_one(text: str) -> int:
    """Read a cap from the command line."""
    if int(text) < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return int(text)


def main(args: list[str]) -> None:
    """Work the claim named on the command line, or run the queue."""
    parser = argparse.ArgumentParser(prog="uv run -m agent")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("claim_id", nargs="?", help="work one claim, like CLM-1001")
    choice.add_argument("--cap", type=at_least_one, help="the most claims to work")
    options = parser.parse_args(args)
    try:
        if options.claim_id:
            work_named_claim(options.claim_id)
        else:
            work_queue(options.cap)
    except (BackendError, httpx.HTTPError) as error:
        sys.exit(f"{type(error).__name__}: {error}")


if __name__ == "__main__":
    load_dotenv(override=True)
    main(sys.argv[1:])
