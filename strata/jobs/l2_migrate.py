"""Warm a new L2 vector backend from an existing in-memory cache."""

from __future__ import annotations

import asyncio

from strata.memory.l2_backend import InMemorySemanticBackend, SemanticBackend, warm_backend


async def run_warm(
    source: SemanticBackend,
    target: SemanticBackend,
) -> int:
    """Re-embed and copy all entries from source to target."""
    return await warm_backend(source, target)


def main() -> None:
    """CLI entrypoint for L2 migration."""
    source = InMemorySemanticBackend()
    target = InMemorySemanticBackend()
    count = asyncio.run(run_warm(source, target))
    print(f"L2 migrate stub: warmed {count} entries")


if __name__ == "__main__":
    main()
