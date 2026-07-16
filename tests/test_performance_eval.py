"""Direct tests for behavior metrics and one-shot final evaluation reports."""
import json
import random

import pytest

from src.maze import generate_corridor_maze


def test_run_match_reports_wall_stagnation_and_visited_cells():
    from src.performance_eval import run_match

    maze = generate_corridor_maze(random.Random(4))
    result = run_match(lambda _env: 3, lambda _env: 0, maze)

    assert result.chaser_wall_rate > 0.9
    assert result.chaser_stagnation_rate > 0.9
    assert result.chaser_visited_cells == 1
    assert result.runner_visited_cells == 1


def test_pair_summary_contains_required_behavior_metrics():
    from src.performance_eval import _evaluate_pair

    mazes = [generate_corridor_maze(random.Random(5))]
    summary = _evaluate_pair(mazes, lambda _env: 4, lambda _env: 0)
    payload = summary.to_dict()

    assert set(payload) >= {
        "games",
        "capture_rate",
        "survival_rate",
        "mean_frames",
        "mean_closest_distance",
        "mean_final_distance",
        "chaser_wall_rate",
        "runner_wall_rate",
        "chaser_stagnation_rate",
        "runner_stagnation_rate",
        "chaser_visited_cells",
        "runner_visited_cells",
        "chaser_route_progress",
        "runner_route_progress",
    }


def test_final_report_is_write_once(tmp_path):
    from src.performance_eval import persist_final_report

    path = tmp_path / "final.json"
    first = {"suite": "final", "maps": 48, "result": "first"}
    persist_final_report(path, first)

    with pytest.raises(FileExistsError, match="already exists"):
        persist_final_report(path, {"result": "second"})

    assert json.loads(path.read_text(encoding="utf-8")) == first
