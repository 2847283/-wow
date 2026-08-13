"""Bounded navigation traces retain enough geometry to explain recovery."""
from src.controller import ActionDecision
from src.maze import Maze
from src.sensors import CURRENT_SENSOR_VERSION
from tools.diagnose_navigation import _trace_match


def _open_maze() -> Maze:
    cols, rows = 10, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    return Maze(cols, rows, grid, (1, 1), (8, 5))


def test_recovery_examples_include_bounded_geometry_and_route_progress():
    stationary = lambda _env: ActionDecision(0, 0, False)
    result = _trace_match(
        _open_maze(),
        stationary,
        stationary,
        sensor_versions={
            "chaser": CURRENT_SENSOR_VERSION,
            "runner": CURRENT_SENSOR_VERSION,
        },
        maze_index=0,
    )

    example = result["roles"]["chaser"]["examples"][0]
    assert example["maze_index"] == 0
    assert example["before_position"] == [30.0, 30.0]
    assert example["after_position"] == [30.0, 30.0]
    assert example["route_distance_before"] == example["route_distance_after"]
    history = example["history"]
    assert len(history) == 8
    assert [item["frame"] for item in history] == list(range(23, 31))
    assert all(item["raw_action"] == 0 for item in history)
    assert all(item["before_cell"] == [1, 1] for item in history)
    assert all(item["after_cell"] == [1, 1] for item in history)


def test_trace_counts_same_cell_position_oscillation():
    calls = {"chaser": 0}

    def alternating(_env):
        calls["chaser"] += 1
        action = 4 if calls["chaser"] % 2 else 3
        return ActionDecision(action, action, False)

    stationary = lambda _env: ActionDecision(0, 0, False)
    result = _trace_match(
        _open_maze(),
        alternating,
        stationary,
        sensor_versions={
            "chaser": CURRENT_SENSOR_VERSION,
            "runner": CURRENT_SENSOR_VERSION,
        },
    )

    chaser = result["roles"]["chaser"]
    assert chaser["subcell_oscillation_games"] == 1
    assert chaser["subcell_oscillation_events"] > 0
    assert chaser["subcell_oscillation_frames"] > 0
    assert chaser["raw_waypoint_reverse_frames"] > 0
