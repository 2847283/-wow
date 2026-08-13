"""Deterministic and leakage-resistant train/selection/final map suites."""
from collections import deque

from src.maze import has_comfortable_route
from src.evaluation_suites import (
    DEMO_MAZE_COUNT,
    DEMO_SEED,
    DEVELOPMENT_SEED,
    FINAL_TEST_SEED,
    SELECTION_GATE_POLICY,
    SELECTION_SEED,
    SUITE_VERSION,
    maze_fingerprint,
    make_final_suite,
    make_development_suite,
    make_demo_suite,
    make_selection_suite,
    make_training_suite,
)


def test_demo_suite_has_all_twelve_playable_structure_variants():
    mazes = make_demo_suite()

    assert DEMO_MAZE_COUNT == 12
    assert DEMO_SEED == 2026080201
    assert len(mazes) == 12
    assert {maze.kind for maze in mazes} == {"corridor", "rooms", "sparse"}
    assert {maze.variant for maze in mazes} == {
        "base", "mirror", "swapped", "mirror-swapped",
    }
    assert all(_connected(maze) for maze in mazes)
    assert all(
        has_comfortable_route(
            maze.grid,
            maze.chaser_start_cell,
            maze.runner_start_cell,
        )
        for maze in mazes
    )
    assert len({maze_fingerprint(maze) for maze in mazes}) == 12


def test_v30_suite_uses_unseen_development_selection_and_final_seeds():
    assert SUITE_VERSION == 30
    assert DEVELOPMENT_SEED == 2026080271
    assert SELECTION_SEED == 2026080272
    assert FINAL_TEST_SEED == 2026080273
    assert SELECTION_GATE_POLICY == (
        "balanced-challenge-self-25-50-abab-10-v3"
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
    development = make_development_suite(24)
    selection = make_selection_suite(24)
    final = make_final_suite(48)

    train_ids = {maze_fingerprint(maze) for maze in train}
    development_ids = {maze_fingerprint(maze) for maze in development}
    selection_ids = {maze_fingerprint(maze) for maze in selection}
    final_ids = {maze_fingerprint(maze) for maze in final}
    assert train_ids.isdisjoint(selection_ids)
    assert train_ids.isdisjoint(final_ids)
    assert development_ids.isdisjoint(train_ids)
    assert development_ids.isdisjoint(selection_ids)
    assert development_ids.isdisjoint(final_ids)
    assert selection_ids.isdisjoint(final_ids)


def test_v30_suites_do_not_reuse_v25_through_v29_or_published_final_maps():
    old_development = make_development_suite(24, seed=2026080135)
    old_selection = make_selection_suite(24, seed=2026080136)
    v26_development = make_development_suite(24, seed=2026080211)
    v26_selection = make_selection_suite(24, seed=2026080212)
    v26_final = make_final_suite(48, seed=2026080213)
    v27_development = make_development_suite(24, seed=2026080231)
    v27_selection = make_selection_suite(24, seed=2026080232)
    v27_final = make_final_suite(48, seed=2026080233)
    v28_development = make_development_suite(24, seed=2026080241)
    v28_selection = make_selection_suite(24, seed=2026080242)
    v28_final = make_final_suite(48, seed=2026080243)
    v29_development = make_development_suite(24, seed=2026080261)
    v29_selection = make_selection_suite(24, seed=2026080262)
    v29_final = make_final_suite(48, seed=2026080263)
    published_final = make_final_suite(48, seed=2026071903)
    old_ids = {
        maze_fingerprint(maze)
        for suite in (
            old_development,
            old_selection,
            v26_development,
            v26_selection,
            v26_final,
            v27_development,
            v27_selection,
            v27_final,
            v28_development,
            v28_selection,
            v28_final,
            v29_development,
            v29_selection,
            v29_final,
            published_final,
        )
        for maze in suite
    }
    new_ids = {
        maze_fingerprint(maze)
        for suite in (
            make_development_suite(24),
            make_selection_suite(24),
            make_final_suite(48),
        )
        for maze in suite
    }

    assert new_ids.isdisjoint(old_ids)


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
