"""Crash-boundary tests for disposable development evaluation."""
from __future__ import annotations

from dataclasses import fields
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest


def _summary_payload() -> dict:
    from src.performance_eval import MatchSummary

    value = {field.name: 0 for field in fields(MatchSummary)}
    value.update({"games": 1, "runner_wins": 1})
    return value


def test_native_worker_exit_is_contained_without_retry_or_result(tmp_path):
    from src.disposable_evaluation import (
        EvaluationWorkerError,
        evaluate_run_generation_isolated,
    )

    launches = []

    def native_exit(command):
        launches.append(command)
        return subprocess.CompletedProcess(command, 0xC0000005)

    with pytest.raises(
        EvaluationWorkerError,
        match="exit 3221225477.*no valid metrics committed",
    ):
        evaluate_run_generation_isolated(
            tmp_path / "run",
            generation=2,
            maze_count=24,
            seed=2026080101,
            launch=native_exit,
            temporary_parent=tmp_path,
        )

    assert len(launches) == 1
    assert list(tmp_path.iterdir()) == []


def test_atomic_matching_worker_result_returns_summaries(tmp_path):
    from src.disposable_evaluation import evaluate_run_generation_isolated

    run_root = tmp_path / "run"
    launched = []

    def write_valid_result(command):
        launched.extend(command)
        result_path = Path(command[command.index("--result-path") + 1])
        summary = _summary_payload()
        result_path.write_text(json.dumps({
            "kind": "development-generation",
            "run_root": str(run_root.resolve()),
            "generation": 7,
            "seed": 2026080112,
            "maze_count": 24,
            "sensor_version": "cell-traversal-policy-v14",
            "metrics": {
                name: summary
                for name in (
                    "ai_self_play",
                    "chaser_vs_stationary",
                    "chaser_vs_random",
                    "route_greedy_vs_runner",
                    "route_greedy_vs_stationary",
                )
            },
        }), encoding="utf-8")
        return subprocess.CompletedProcess(command, 0)

    result = evaluate_run_generation_isolated(
        run_root,
        generation=7,
        maze_count=24,
        seed=2026080112,
        sensor_version="cell-traversal-policy-v14",
        launch=write_valid_result,
        temporary_parent=tmp_path,
    )

    assert result["ai_self_play"].games == 1
    assert result["ai_self_play"].runner_survival_rate == 1.0
    assert "--sensor-version" in launched
    assert "cell-traversal-policy-v14" in launched
    assert list(tmp_path.iterdir()) == []


def test_worker_commits_complete_metrics_only_after_evaluation(
        monkeypatch,
        tmp_path,
        ):
    import src.performance_eval as performance
    from src.disposable_evaluation import run_development_worker

    class Summary:
        def to_dict(self):
            return _summary_payload()

    monkeypatch.setattr(
        performance,
        "evaluate_run_generation",
        lambda *_args, **_kwargs: {
            name: Summary()
            for name in (
                "ai_self_play",
                "chaser_vs_stationary",
                "chaser_vs_random",
                "route_greedy_vs_runner",
                "route_greedy_vs_stationary",
            )
        },
    )
    result_path = tmp_path / "result.json"
    run_root = tmp_path / "run"

    run_development_worker(
        run_root=run_root,
        result_path=result_path,
        generation=2,
        maze_count=24,
        seed=2026080101,
        sensor_version="cell-traversal-policy-v14",
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["kind"] == "development-generation"
    assert payload["run_root"] == str(run_root.resolve())
    assert payload["generation"] == 2
    assert payload["sensor_version"] == "cell-traversal-policy-v14"
    assert set(payload["metrics"]) == {
        "ai_self_play",
        "chaser_vs_stationary",
        "chaser_vs_random",
        "route_greedy_vs_runner",
        "route_greedy_vs_stationary",
    }


def test_zero_exit_with_partial_metrics_is_rejected(tmp_path):
    from src.disposable_evaluation import (
        EvaluationWorkerError,
        evaluate_run_generation_isolated,
    )

    run_root = tmp_path / "run"

    def write_partial_result(command):
        result_path = Path(command[command.index("--result-path") + 1])
        summary = _summary_payload()
        summary.pop("runner_max_recovery_frames")
        result_path.write_text(json.dumps({
            "kind": "development-generation",
            "run_root": str(run_root.resolve()),
            "generation": 2,
            "seed": 2026080101,
            "maze_count": 24,
            "sensor_version": "cell-traversal-policy-v14",
            "metrics": {
                name: summary
                for name in (
                    "ai_self_play",
                    "chaser_vs_stationary",
                    "chaser_vs_random",
                    "route_greedy_vs_runner",
                    "route_greedy_vs_stationary",
                )
            },
        }), encoding="utf-8")
        return subprocess.CompletedProcess(command, 0)

    with pytest.raises(EvaluationWorkerError, match="no valid metrics"):
        evaluate_run_generation_isolated(
            run_root,
            generation=2,
            maze_count=24,
            seed=2026080101,
            sensor_version="cell-traversal-policy-v14",
            launch=write_partial_result,
            temporary_parent=tmp_path,
        )

    assert list(tmp_path.iterdir()) == []


def test_evaluate_run_cli_delegates_to_disposable_current_sensor(
        monkeypatch,
        tmp_path,
        capsys,
        ):
    import main
    import src.disposable_evaluation as disposable
    from src.sensors import CURRENT_SENSOR_VERSION

    run_root = tmp_path / "run"
    run_root.mkdir()
    (run_root / "manifest.json").write_text("{}", encoding="utf-8")
    captured = {}
    summary = SimpleNamespace(
        chaser_capture_rate=0.5,
        runner_survival_rate=0.5,
        mean_frames=100.0,
        chaser_wall_event_rate=0.0,
        runner_wall_event_rate=0.0,
        chaser_abab_event_rate=0.0,
        runner_abab_event_rate=0.0,
        chaser_blocked_30_rate=0.0,
        runner_blocked_30_rate=0.0,
        chaser_recovery_dependency_rate=0.0,
        runner_recovery_dependency_rate=0.0,
        chaser_max_recovery_frames=0,
        runner_max_recovery_frames=0,
    )

    def fake_isolated(root, **kwargs):
        captured.update({"root": root, **kwargs})
        return {"ai_self_play": summary}

    monkeypatch.setattr(
        disposable,
        "evaluate_run_generation_isolated",
        fake_isolated,
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "main.py",
            "--state-path", str(run_root / "training_state.pkl"),
            "--generation", "2",
            "--seed", "2026080112",
            "--force-current-sensor",
            "evaluate-run", "24",
        ],
    )

    main.main()

    assert captured == {
        "root": run_root.resolve(),
        "generation": 2,
        "maze_count": 24,
        "seed": 2026080112,
        "sensor_version": CURRENT_SENSOR_VERSION,
    }
    output = capsys.readouterr().out
    for metric in (
            "C-ABAB=", "R-ABAB=",
            "C-blocked30=", "R-blocked30=",
            "C-max-recovery=", "R-max-recovery=",
            ):
        assert metric in output


def test_force_current_sensor_is_rejected_for_non_development_commands(
        monkeypatch,
        ):
    import main

    monkeypatch.setattr(
        "sys.argv",
        ["main.py", "--force-current-sensor", "watch"],
    )

    with pytest.raises(SystemExit) as error:
        main.main()

    assert error.value.code == 2
