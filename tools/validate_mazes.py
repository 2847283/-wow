"""Scan deterministic maze seeds against production playability invariants."""
from __future__ import annotations

import argparse
import random

from src.maze import (
    comfortable_component,
    generate_varied_maze,
    has_comfortable_route,
    validate_explicit_doors,
    with_random_starts,
)


MAZE_KINDS = ("corridor", "rooms", "sparse")


def validate_seed(kind: str, seed: int) -> None:
    rng = random.Random(seed)
    maze = generate_varied_maze(rng, kind)
    starts = maze.chaser_start_cell, maze.runner_start_cell
    if any(maze.is_wall(*cell) for cell in starts):
        raise AssertionError(f"{kind} seed {seed}: start is inside a wall")
    if not has_comfortable_route(maze.grid, *starts):
        raise AssertionError(f"{kind} seed {seed}: fixed starts lack comfortable route")
    if not validate_explicit_doors(maze):
        raise AssertionError(f"{kind} seed {seed}: invalid explicit door segment")

    randomized = with_random_starts(maze, rng)
    component = comfortable_component(
        randomized.grid,
        randomized.chaser_start_cell,
    )
    if randomized.runner_start_cell not in component:
        raise AssertionError(
            f"{kind} seed {seed}: random starts cross comfortable components"
        )
    if any(randomized.is_wall(*cell) for cell in (
        randomized.chaser_start_cell,
        randomized.runner_start_cell,
    )):
        raise AssertionError(f"{kind} seed {seed}: random start is inside a wall")


def scan(seed_count: int) -> dict[str, int]:
    if seed_count < 1:
        raise ValueError("seed_count must be at least 1")
    counts = {}
    for kind in MAZE_KINDS:
        for seed in range(seed_count):
            validate_seed(kind, seed)
        counts[kind] = seed_count
    return counts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, default=200)
    args = parser.parse_args()
    counts = scan(args.seeds)
    print(
        "[maze-scan] passed "
        + " ".join(f"{kind}={count}" for kind, count in counts.items())
    )


if __name__ == "__main__":
    main()
