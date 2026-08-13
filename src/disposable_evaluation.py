"""Disposable process boundary for development-only behavior evaluation."""
from __future__ import annotations

import argparse
from dataclasses import fields
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from typing import Callable

from src.checkpoint_io import atomic_json_dump
from src.evaluation_suites import DEVELOPMENT_SEED
from src.performance_eval import MatchSummary
from src.project_paths import PROJECT_ROOT
from src.resilient_training import suppress_windows_crash_dialogs


DEVELOPMENT_WORKER_TIMEOUT_SECONDS = 300


class EvaluationWorkerError(RuntimeError):
    """A disposable evaluator exited without committing valid metrics."""


_REQUIRED_MATCHUPS = {
    "ai_self_play",
    "chaser_vs_stationary",
    "chaser_vs_random",
    "route_greedy_vs_runner",
    "route_greedy_vs_stationary",
}


def _read_result(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _summaries_from_payload(payload: object) -> dict[str, MatchSummary]:
    if not isinstance(payload, dict) or not _REQUIRED_MATCHUPS.issubset(payload):
        raise ValueError("development metrics are incomplete")
    names = {field.name for field in fields(MatchSummary)}
    summaries = {}
    for label, raw in payload.items():
        if not isinstance(raw, dict):
            raise ValueError(f"invalid development summary {label!r}")
        summaries[label] = MatchSummary(**{
            name: raw[name]
            for name in names
        })
    return summaries


def _matching_result(
        payload: dict | None,
        *,
        run_root: Path,
        generation: int,
        maze_count: int,
        seed: int,
        sensor_version: str | None,
        ) -> dict[str, MatchSummary] | None:
    if payload is None:
        return None
    expected = {
        "kind": "development-generation",
        "run_root": str(run_root),
        "generation": generation,
        "seed": seed,
        "maze_count": maze_count,
    }
    if any(payload.get(name) != value for name, value in expected.items()):
        return None
    actual_sensor = payload.get("sensor_version")
    if not isinstance(actual_sensor, str) or not actual_sensor:
        return None
    if sensor_version is not None and actual_sensor != sensor_version:
        return None
    try:
        return _summaries_from_payload(payload.get("metrics"))
    except (KeyError, TypeError, ValueError):
        return None


def _launch_worker(command: list[str]) -> subprocess.CompletedProcess:
    suppress_windows_crash_dialogs()
    environment = os.environ.copy()
    environment["PYTHONFAULTHANDLER"] = "1"
    return subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=environment,
        timeout=DEVELOPMENT_WORKER_TIMEOUT_SECONDS,
        check=False,
    )


def _worker_command(
        *,
        run_root: Path,
        result_path: Path,
        generation: int,
        maze_count: int,
        seed: int,
        sensor_version: str | None,
        ) -> list[str]:
    command = [
        sys.executable,
        "-X",
        "faulthandler",
        "-m",
        "src.disposable_evaluation",
        "--worker",
        "--run-root",
        str(run_root),
        "--result-path",
        str(result_path),
        "--generation",
        str(generation),
        "--maze-count",
        str(maze_count),
        "--seed",
        str(seed),
    ]
    if sensor_version is not None:
        command.extend(("--sensor-version", sensor_version))
    return command


def run_development_worker(
        *,
        run_root: str | Path,
        result_path: str | Path,
        generation: int,
        maze_count: int,
        seed: int,
        sensor_version: str | None,
        ) -> None:
    """Evaluate one request and atomically publish only complete summaries."""
    from src.performance_eval import evaluate_run_generation

    root = Path(run_root).resolve()
    summaries = evaluate_run_generation(
        root,
        generation=generation,
        maze_count=maze_count,
        seed=seed,
        sensor_version=sensor_version,
    )
    if not _REQUIRED_MATCHUPS.issubset(summaries):
        raise ValueError("development worker returned incomplete matchups")
    payload = {
        "kind": "development-generation",
        "run_root": str(root),
        "generation": generation,
        "seed": seed,
        "maze_count": maze_count,
        "sensor_version": sensor_version or "committed-manifest",
        "metrics": {
            name: summary.to_dict()
            for name, summary in summaries.items()
        },
    }
    atomic_json_dump(payload, result_path)


def _worker_main() -> None:
    parser = argparse.ArgumentParser(
        description="Disposable development generation evaluator",
    )
    parser.add_argument("--worker", action="store_true", required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--result-path", type=Path, required=True)
    parser.add_argument("--generation", type=int, required=True)
    parser.add_argument("--maze-count", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--sensor-version")
    arguments = parser.parse_args()
    suppress_windows_crash_dialogs()
    run_development_worker(
        run_root=arguments.run_root,
        result_path=arguments.result_path,
        generation=arguments.generation,
        maze_count=arguments.maze_count,
        seed=arguments.seed,
        sensor_version=arguments.sensor_version,
    )


def evaluate_run_generation_isolated(
        run_root: str | Path,
        *,
        generation: int,
        maze_count: int = 24,
        seed: int = DEVELOPMENT_SEED,
        sensor_version: str | None = None,
        launch: Callable[[list[str]], subprocess.CompletedProcess]
        = _launch_worker,
        temporary_parent: str | Path | None = None,
        ) -> dict[str, MatchSummary]:
    """Evaluate in one child; never accept an uncommitted or partial result."""
    root = Path(run_root).resolve()
    parent = None if temporary_parent is None else str(temporary_parent)
    with TemporaryDirectory(
            prefix="ai-nav-development-",
            dir=parent,
            ) as temporary:
        result_path = Path(temporary) / "result.json"
        command = _worker_command(
            run_root=root,
            result_path=result_path,
            generation=generation,
            maze_count=maze_count,
            seed=seed,
            sensor_version=sensor_version,
        )
        try:
            completed = launch(command)
            status: str | int = completed.returncode
        except subprocess.TimeoutExpired:
            status = "timeout"
        summaries = _matching_result(
            _read_result(result_path),
            run_root=root,
            generation=generation,
            maze_count=maze_count,
            seed=seed,
            sensor_version=sensor_version,
        )
        if status == 0 and summaries is not None:
            return summaries
        raise EvaluationWorkerError(
            f"development evaluation worker exit {status}; "
            "no valid metrics committed"
        )


if __name__ == "__main__":
    _worker_main()
