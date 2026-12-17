from __future__ import annotations

from backend.src.db import EmberCareDynamoRepository


def main() -> None:
    repo = EmberCareDynamoRepository()
    count = repo.seed_notices()
    print(f"Seeded {count} winter welfare notices.")


if __name__ == "__main__":
    main()
