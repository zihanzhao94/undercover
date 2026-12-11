"""Rebuild the UnderCover database from data/: uv run -m backend.seed"""

from backend import store


def main() -> None:
    """Rebuild the database and say what it holds."""
    counts = store.seed()
    print(
        "Seeded {claims} claims, {policies} policies, {customers} customers, "
        "{plans} plans, {handlers} handlers".format(**counts)
    )


if __name__ == "__main__":
    main()
