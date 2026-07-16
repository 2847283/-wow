"""Deterministic and leakage-resistant train/selection/final map suites."""
from collections import deque

from src.evaluation_suites import (
    maze_fingerprint,
    make_final_suite,
    make_selection_suite,
    make_training_suite,
)


def _connected(maze) -> bool:
    start = maze.chaser_start_cell
    target = maze.runner_start_cell
    queue = deque([start])
    seen = {start}
    while queue:
        cell = queue.popleft()
        if cell == target:
            return True
        x, y = cell
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = x + dx, y + dy
            if neighbor not in seen and not maze.is_wall(*neighbor):
                seen.add(neighbor)
                queue.append(neighbor)
    return False


def test_train_selection_and_final_suites_are_disjoint():
    train = make_training_suite(12, seed=2026071601)
    selection = make_selection_suite(24)
    final = make_final_suite(48)

    train_ids = {maze_fingerprint(maze) for maze in train}
    selection_ids = {maze_fingerprint(maze) for maze in selection}
    final_ids = {maze_fingerprint(maze) for maze in final}
    assert train_ids.isdisjoint(selection_ids)
    assert train_ids.isdisjoint(final_ids)
    assert selection_ids.isdisjoint(final_ids)


def test_final_suite_has_structures_mirrors_swaps_and_random_starts():
    mazes = make_final_suite(48)

    assert len(mazes) == 48
    assert {maze.kind for maze in mazes} == {"corridor", "rooms", "sparse"}
    assert {maze.variant for maze in mazes} == {
        "base", "mirror", "swapped", "mirror-swapped",
    }
    assert any(maze.chaser_start_cell != (1, 1) for maze in mazes)
    assert all(_connected(maze) for maze in mazes)


def test_suites_are_reproducible():
    first = make_final_suite(48)
    second = make_final_suite(48)
    assert [maze_fingerprint(maze) for maze in first] == [
        maze_fingerprint(maze) for maze in second
    ]
