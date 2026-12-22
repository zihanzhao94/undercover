"""Work the queue with the UnderCover Agent: uv run -m agent [CLM-1001]"""

import sys

import httpx

from agent.backend import BackendError
from agent.main import describe, work_one, work_queue


def main(args: list[str]) -> None:
    """Work the claim named on the command line, or every waiting claim."""
    try:
        if args:
            work_one(args[0])
        else:
            work_queue()
    except (BackendError, httpx.HTTPError) as error:
        sys.exit(describe(error))


if __name__ == "__main__":
    main(sys.argv[1:])
