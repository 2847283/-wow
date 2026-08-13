"""Deterministic, disjoint maze suites for training, selection, and final test."""
from __future__ import annotations

import hashlib
import json
import math
import random

from src.maze import (
    Maze,
    generate_varied_maze,
    mirror_maze,
    swap_starts,
    with_random_starts,
)


SUITE_VERSION = 30
DEVELOPMENT_SEED = 2026080271
SELECTION_SEED = 2026080272
FINAL_TEST_SEED = 2026080273
SELECTION_GATE_POLICY = "balanced-challenge-self-25-50-abab-10-v3"
DEMO_SEED = 2026080201
DEMO_MAZE_COUNT = 12
MAZE_KINDS = ("corridor", "rooms", "sparse")


def maze_fingerprint(maze: Maze) -> str:
    payload = {
        "grid": ["".join(row) for row in maze.grid],
        "chaser_start": maze.chaser_start_cell,
        "runner_start": maze.runner_start_cell,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def make_training_suite(count: int, *, seed: int | float) -> list[Maze]:
    if count < 1:
        raise ValueError("training maze count must be at least 1")
    rng = random.Random(seed)
    return [
        with_random_starts(
            generate_varied_maze(rng, MAZE_KINDS[index % len(MAZE_KINDS)]),
            rng,
        )
        for index in range(count)
    ]


def _variant_suite(count: int, seed: int) -> list[Maze]:
    if count < 1:
        raise ValueError("maze count must be at least 1")
    rng = random.Random(seed)
    mazes: list[Maze] = []
    for group in range(math.ceil(count / 4)):
        kind = MAZE_KINDS[group % len(MAZE_KINDS)]
        base = with_random_starts(generate_varied_maze(rng, kind), rng)
        mirrored = mirror_maze(base)
        variants = [
            base,
            mirrored,
            swap_starts(base),
            swap_starts(mirrored, variant="mirror-swapped"),
        ]
        mazes.extend(variants)
    return mazes[:count]


def make_selection_suite(
        count: int = 24,
        *,
        seed: int = SELECTION_SEED,
        ) -> list[Maze]:
    return _variant_suite(count, seed)


def make_development_suite(
        count: int = 24,
        *,
        seed: int = DEVELOPMENT_SEED,
        ) -> list[Maze]:
    return _variant_suite(count, seed)


def make_demo_suite() -> list[Maze]:
    """Return the fixed 12-map human play/watch showcase."""
    return _variant_suite(DEMO_MAZE_COUNT, DEMO_SEED)


def make_final_suite(
        count: int = 48,
        *,
        seed: int = FINAL_TEST_SEED,
        ) -> list[Maze]:
    if count < 48:
        raise ValueError("the independent final suite requires at least 48 maps")
    return _variant_suite(count, seed)
