"""Select one compatible same-generation chaser/runner pair."""
from __future__ import annotations

import argparse
from dataclasses import fields
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Callable

from src.checkpoint_io import (
    CHAMPION_PAIR_VARIANT,
    MANIFEST_VERSION,
    SELECTION_CANDIDATE_PROTOCOL_VERSION,
    SELECTION_PAIR_SOURCES,
    atomic_json_dump,
    available_selection_variants,
    committed_generations,
    load_generation,
    load_run_manifest,
    resolve_generation_pair,
)
from src.behavior_config import behavior_config_sha256
from src.evaluation_suites import (
    SELECTION_GATE_POLICY,
    SELECTION_SEED,
    SUITE_VERSION,
    make_selection_suite,
)
from src.evaluation_suites import maze_fingerprint
from src.performance_eval import (
    GenomeBundle,
    MatchSummary,
    bundle_from_run,
    evaluate_bundle,
)
from src.project_paths import PROJECT_ROOT, RUNS_ROOT
from src.maze import MAZE_VERSION
from src.resilient_training import STATE_VERSION
from src.sensors import CURRENT_SENSOR_VERSION


FORMAL_V3_RUN = RUNS_ROOT / "formal-20260716-v3"
MAX_SELECTION_RETRIES = 8
SELECTION_WORKER_TIMEOUT_SECONDS = 300
SELECTION_CANDIDATE_VARIANTS = tuple(SELECTION_PAIR_SOURCES)
SELECTION_SELF_PLAY_SURVIVAL_MIN = 0.25
SELECTION_SELF_PLAY_SURVIVAL_MAX = 0.50
SELECTION_ABAB_EVENT_RATE_MAX = 0.10


class SelectionGateError(RuntimeError):
    """No same-generation pair meets the frozen selection requirements."""


def _deduplicated_selection_variants(
        values: dict,
        manifest: dict,
        ) -> tuple[tuple[str, ...], dict[str, list[str]]]:
    """Keep the first declared variant for each same-generation SHA pair."""
    canonical: list[str] = []
    equivalent: dict[str, list[str]] = {}
    seen: dict[tuple[str, str], str] = {}
    for variant in available_selection_variants(values, manifest):
        chaser_source, runner_source = SELECTION_PAIR_SOURCES[variant]
        pair_sha = (
            manifest["files"][chaser_source]["sha256"],
            manifest["files"][runner_source]["sha256"],
        )
        existing = seen.get(pair_sha)
        if existing is not None:
            equivalent[existing].append(variant)
            continue
        seen[pair_sha] = variant
        canonical.append(variant)
        equivalent[variant] = []
    return tuple(canonical), equivalent


def _validate_selectable_run(root: Path) -> dict:
    """Refuse to mutate runs created under older behavior semantics."""
    return load_run_manifest(
        root,
        expected_state_version=STATE_VERSION,
        expected_sensor_version=CURRENT_SENSOR_VERSION,
        expected_maze_version=MAZE_VERSION,
        expected_behavior_config_sha256=behavior_config_sha256(
            state_version=STATE_VERSION,
            manifest_version=MANIFEST_VERSION,
        ),
    )


def _write_immutable_json(value: dict, path: Path, *, label: str) -> None:
    """Create a report once; an identical retry is a no-op."""
    if path.exists():
        existing = _read_worker_result(path)
        canonical = lambda item: json.dumps(  # noqa: E731
            item,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        if existing is not None and canonical(existing) == canonical(value):
            return
        raise FileExistsError(f"{label} already exists with different content: {path}")
    atomic_json_dump(value, path)


def _read_worker_result(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _launch_selection_worker(command: list[str]) -> subprocess.CompletedProcess:
    environment = os.environ.copy()
    environment["PYTHONFAULTHANDLER"] = "1"
    return subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=environment,
        timeout=SELECTION_WORKER_TIMEOUT_SECONDS,
        check=False,
    )


def _run_worker_until_result(
        result_path: Path,
        command: list[str],
        validate: Callable[[dict], bool],
        *,
        launch: Callable[[list[str]], subprocess.CompletedProcess]
        = _launch_selection_worker,
        max_retries: int = MAX_SELECTION_RETRIES,
        ) -> dict:
    """Return one atomically committed worker result, retrying native exits."""
    for attempt in range(1, max_retries + 1):
        committed = _read_worker_result(result_path)
        if committed is not None and validate(committed):
            return committed
        try:
            completed = launch(command)
            return_code = completed.returncode
        except subprocess.TimeoutExpired:
            return_code = "timeout"
        committed = _read_worker_result(result_path)
        if committed is not None and validate(committed):
            return committed
        print(
            f"[select-best] worker attempt {attempt}/{max_retries} "
            f"failed ({return_code}); retrying uncommitted work"
        )
    raise RuntimeError(
        f"selection worker failed {max_retries} times without a valid result: "
        f"{result_path}"
    )


def _summaries_from_payload(payload: dict) -> dict[str, MatchSummary]:
    names = {field.name for field in fields(MatchSummary)}
    summaries = {}
    for label, raw in payload.items():
        if not isinstance(raw, dict):
            raise ValueError(f"invalid summary payload for {label!r}")
        summaries[label] = MatchSummary(**{
            name: raw[name]
            for name in names
        })
    return summaries


def _valid_metrics_payload(value: object) -> bool:
    if not isinstance(value, dict):
        return False
    required = {
        "chaser_vs_stationary",
        "chaser_vs_random",
        "route_greedy_vs_runner",
        "ai_self_play",
    }
    if not required.issubset(value):
        return False
    try:
        _summaries_from_payload(value)
    except (KeyError, TypeError, ValueError):
        return False
    return True


def _selection_worker_command(
        *,
        run_root: Path,
        result_path: Path,
        seed: int,
        maze_count: int,
        generation: int | None = None,
        candidate_variant: str | None = None,
        baseline_run_root: Path | None = None,
        ) -> list[str]:
    command = [
        sys.executable,
        "-X",
        "faulthandler",
        "-m",
        "src.checkpoint_selection",
        "--worker",
        "--run-root",
        str(run_root),
        "--result-path",
        str(result_path),
        "--seed",
        str(seed),
        "--maze-count",
        str(maze_count),
    ]
    if generation is not None:
        command.extend(("--generation", str(generation)))
        command.extend((
            "--candidate-variant",
            candidate_variant or CHAMPION_PAIR_VARIANT,
        ))
    elif baseline_run_root is not None:
        command.extend(("--baseline-run-root", str(baseline_run_root)))
    else:
        raise ValueError("selection worker requires a generation or baseline")
    return command


def _run_selection_worker(
        *,
        run_root: Path,
        result_path: Path,
        seed: int,
        maze_count: int,
        generation: int | None,
        candidate_variant: str | None,
        baseline_run_root: Path | None,
        ) -> None:
    mazes = make_selection_suite(maze_count, seed=seed)
    fingerprints = [maze_fingerprint(maze) for maze in mazes]
    if generation is None:
        if baseline_run_root is None:
            raise ValueError("baseline worker requires a baseline run")
        baseline_root = baseline_run_root.resolve()
        summaries = evaluate_bundle(
            mazes,
            bundle_from_run(baseline_root),
            seed=seed,
        )
        payload = {
            "kind": "baseline",
            "run_root": str(run_root.resolve()),
            "baseline_run_root": str(baseline_root),
            "seed": seed,
            "maze_count": len(mazes),
            "maze_fingerprints": fingerprints,
            "metrics": {
                name: summary.to_dict()
                for name, summary in summaries.items()
            },
        }
    else:
        values, manifest = load_generation(run_root, generation)
        variant = candidate_variant or CHAMPION_PAIR_VARIANT
        if variant not in available_selection_variants(values, manifest):
            atomic_json_dump({
                "kind": "generation",
                "run_root": str(run_root.resolve()),
                "generation": generation,
                "candidate_protocol_version": (
                    SELECTION_CANDIDATE_PROTOCOL_VERSION
                ),
                "candidate_variant": variant,
                "available": False,
                "seed": seed,
                "maze_count": len(mazes),
                "maze_fingerprints": fingerprints,
            }, result_path)
            return
        (
            chaser,
            runner,
            chaser_source,
            runner_source,
            chaser_sha256,
            runner_sha256,
        ) = resolve_generation_pair(values, manifest, variant)
        bundle = GenomeBundle(
            chaser=chaser,
            runner=runner,
            label=f"gen{generation}-{variant}",
            sensor_version=manifest.get(
                "sensor_version", CURRENT_SENSOR_VERSION,
            ),
            legal_mask=True,
            generation=generation,
        )
        summaries = evaluate_bundle(mazes, bundle, seed=seed)
        payload = {
            "kind": "generation",
            "run_root": str(run_root.resolve()),
            "generation": generation,
            "candidate_protocol_version": SELECTION_CANDIDATE_PROTOCOL_VERSION,
            "candidate_variant": variant,
            "available": True,
            "seed": seed,
            "maze_count": len(mazes),
            "maze_fingerprints": fingerprints,
            "chaser_source": chaser_source,
            "runner_source": runner_source,
            "chaser_sha256": chaser_sha256,
            "runner_sha256": runner_sha256,
            "metrics": {
                name: summary.to_dict()
                for name, summary in summaries.items()
            },
        }
    atomic_json_dump(payload, result_path)


def _worker_main() -> None:
    parser = argparse.ArgumentParser(description="Disposable selection evaluator")
    parser.add_argument("--worker", action="store_true", required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    parser.add_argument("--result-path", type=Path, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--maze-count", type=int, required=True)
    parser.add_argument("--generation", type=int)
    parser.add_argument("--candidate-variant", choices=SELECTION_CANDIDATE_VARIANTS)
    parser.add_argument("--baseline-run-root", type=Path)
    arguments = parser.parse_args()
    _run_selection_worker(
        run_root=arguments.run_root,
        result_path=arguments.result_path,
        seed=arguments.seed,
        maze_count=arguments.maze_count,
        generation=arguments.generation,
        candidate_variant=arguments.candidate_variant,
        baseline_run_root=arguments.baseline_run_root,
    )


def persist_frozen_selection(path: Path, metadata: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    reservation = path.with_name(f".{path.name}.reservation")
    if path.exists():
        raise FileExistsError(f"selection is already frozen: {path}")
    try:
        descriptor = os.open(reservation, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as error:
        raise FileExistsError(f"selection is already running: {path}") from error
    try:
        os.close(descriptor)
        if path.exists():
            raise FileExistsError(f"selection is already frozen: {path}")
        atomic_json_dump(metadata, path)
    finally:
        try:
            reservation.unlink()
        except FileNotFoundError:
            pass


def _maximum(summaries: tuple, attribute: str) -> float:
    return max(float(getattr(summary, attribute)) for summary in summaries)


def selection_gate_results(
        summaries: dict,
        *,
        baseline_random_capture: float,
        ) -> dict:
    random_runner = summaries["chaser_vs_random"]
    greedy = summaries["route_greedy_vs_runner"]
    self_play = summaries["ai_self_play"]
    chaser_navigation = self_play, random_runner
    runner_navigation = self_play, greedy
    observed = {
        "runner_vs_route_greedy_survival": greedy.runner_survival_rate,
        "self_play_runner_survival": self_play.runner_survival_rate,
        "chaser_blocked_30_rate": _maximum(
            chaser_navigation, "chaser_blocked_30_rate",
        ),
        "runner_blocked_30_rate": _maximum(
            runner_navigation, "runner_blocked_30_rate",
        ),
        "chaser_wall_event_rate": _maximum(
            chaser_navigation, "chaser_wall_event_rate",
        ),
        "runner_wall_event_rate": _maximum(
            runner_navigation, "runner_wall_event_rate",
        ),
        "chaser_abab_event_rate": _maximum(
            chaser_navigation, "chaser_abab_event_rate",
        ),
        "runner_abab_event_rate": _maximum(
            runner_navigation, "runner_abab_event_rate",
        ),
        "chaser_recovery_dependency_rate": _maximum(
            chaser_navigation, "chaser_recovery_dependency_rate",
        ),
        "runner_recovery_dependency_rate": _maximum(
            runner_navigation, "runner_recovery_dependency_rate",
        ),
        "chaser_max_recovery_frames": _maximum(
            chaser_navigation, "chaser_max_recovery_frames",
        ),
        "runner_max_recovery_frames": _maximum(
            runner_navigation, "runner_max_recovery_frames",
        ),
        "chaser_vs_random_capture": random_runner.chaser_capture_rate,
        "formal_v3_chaser_vs_random_capture": baseline_random_capture,
    }
    checks = {
        "runner_vs_route_greedy_survival": (
            0.25 <= observed["runner_vs_route_greedy_survival"] <= 0.50
        ),
        "self_play_runner_survival": (
            SELECTION_SELF_PLAY_SURVIVAL_MIN
            <= observed["self_play_runner_survival"]
            <= SELECTION_SELF_PLAY_SURVIVAL_MAX
        ),
        "blocked_30": (
            observed["chaser_blocked_30_rate"] == 0.0
            and observed["runner_blocked_30_rate"] == 0.0
        ),
        "wall_events": (
            observed["chaser_wall_event_rate"] <= 0.05
            and observed["runner_wall_event_rate"] <= 0.05
        ),
        "abab_events": (
            observed["chaser_abab_event_rate"] <= SELECTION_ABAB_EVENT_RATE_MAX
            and observed["runner_abab_event_rate"] <= SELECTION_ABAB_EVENT_RATE_MAX
        ),
        "recovery_dependency": (
            observed["chaser_recovery_dependency_rate"] <= 0.10
            and observed["runner_recovery_dependency_rate"] <= 0.10
        ),
        "recovery_duration": (
            observed["chaser_max_recovery_frames"] <= 20
            and observed["runner_max_recovery_frames"] <= 20
        ),
        "random_runner_regression": (
            observed["chaser_vs_random_capture"]
            >= baseline_random_capture - 0.02
        ),
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "observed": observed,
        "thresholds": {
            "runner_vs_route_greedy_survival": [0.25, 0.50],
            "self_play_runner_survival": [
                SELECTION_SELF_PLAY_SURVIVAL_MIN,
                SELECTION_SELF_PLAY_SURVIVAL_MAX,
            ],
            "blocked_30_rate_max": 0.0,
            "wall_event_rate_max": 0.05,
            "abab_event_rate_max": SELECTION_ABAB_EVENT_RATE_MAX,
            "recovery_dependency_rate_max": 0.10,
            "recovery_frames_max": 20,
            "random_runner_regression_max": 0.02,
        },
    }


def _selection_scores(summaries: dict) -> tuple[float, float, tuple]:
    stationary = summaries["chaser_vs_stationary"]
    random_runner = summaries["chaser_vs_random"]
    greedy = summaries["route_greedy_vs_runner"]
    self_play = summaries["ai_self_play"]

    chaser_score = (
        0.5 * (
            stationary.chaser_capture_rate
            + random_runner.chaser_capture_rate
        )
        + 0.1 * min(
            1.0,
            (
                stationary.chaser_route_progress
                + random_runner.chaser_route_progress
            ) / 2000.0,
        )
        - 0.2 * (
            stationary.chaser_wall_rate
            + random_runner.chaser_wall_rate
        ) / 2.0
        - 0.1 * (
            stationary.chaser_stagnation_rate
            + random_runner.chaser_stagnation_rate
        ) / 2.0
    )
    runner_score = (
        greedy.runner_survival_rate
        + 0.2 * min(1.0, greedy.runner_visited_cells / 50.0)
        + 0.1 * min(1.0, greedy.runner_route_progress / 1000.0)
        - 0.25 * greedy.runner_wall_rate
        - 0.2 * greedy.runner_stagnation_rate
    )
    behavior_penalty = (
        self_play.chaser_wall_rate
        + self_play.runner_wall_rate
        + self_play.chaser_stagnation_rate
        + self_play.runner_stagnation_rate
    )
    key = (
        min(chaser_score, runner_score),
        chaser_score + runner_score,
        -behavior_penalty,
    )
    return chaser_score, runner_score, key


def select_best(
        run_root: str | Path,
        maze_count: int = 24,
        seed: int = SELECTION_SEED,
        generation_count: int | None = None,
        baseline_run_root: str | Path = FORMAL_V3_RUN,
        baseline_random_capture: float | None = None,
        ) -> dict:
    """Evaluate complete generation pairs on selection data only."""
    if maze_count < 24:
        raise ValueError("selection schema v2 requires at least 24 maps")
    if seed != SELECTION_SEED:
        raise ValueError(
            f"selection schema v2 requires frozen seed {SELECTION_SEED}"
        )
    root = Path(run_root).resolve()
    _validate_selectable_run(root)
    output = root / "metadata" / "selection.json"
    if output.exists():
        raise FileExistsError(f"selection is already frozen: {output}")
    generations = list(committed_generations(root))
    if generation_count is not None:
        generations = generations[:generation_count]
    if not generations:
        raise ValueError("no committed generation is available for selection")
    mazes = make_selection_suite(maze_count, seed=seed)
    fingerprints = [maze_fingerprint(maze) for maze in mazes]
    use_disposable_workers = baseline_random_capture is None
    work_root = (
        root
        / "metadata"
        / f"selection-work-v{SUITE_VERSION}"
        / f"candidate-protocol-{SELECTION_CANDIDATE_PROTOCOL_VERSION}"
        / f"seed-{seed}-maps-{maze_count}"
    )
    if use_disposable_workers:
        baseline_root = Path(baseline_run_root).resolve()
        baseline_result = work_root / "baseline.json"
        baseline_command = _selection_worker_command(
            run_root=root,
            result_path=baseline_result,
            seed=seed,
            maze_count=maze_count,
            baseline_run_root=baseline_root,
        )

        def valid_baseline(value: dict) -> bool:
            return (
                value.get("kind") == "baseline"
                and value.get("run_root") == str(root)
                and value.get("baseline_run_root") == str(baseline_root)
                and value.get("seed") == seed
                and value.get("maze_count") == len(mazes)
                and value.get("maze_fingerprints") == fingerprints
                and _valid_metrics_payload(value.get("metrics"))
            )

        baseline_payload = _run_worker_until_result(
            baseline_result,
            baseline_command,
            valid_baseline,
        )
        baseline_summaries = _summaries_from_payload(
            baseline_payload["metrics"]
        )
        baseline_random_capture = baseline_summaries[
            "chaser_vs_random"
        ].chaser_capture_rate
    winner = None
    candidates = []

    for generation in generations:
        values, manifest = load_generation(root, generation)
        (
            available_variant_order,
            equivalent_variants,
        ) = _deduplicated_selection_variants(values, manifest)
        available_variants = set(available_variant_order)
        variants = available_variant_order
        generation_floor = None
        for variant_index, candidate_variant in enumerate(variants):
            if use_disposable_workers:
                generation_result = work_root / (
                    f"generation-{generation:06d}-{candidate_variant}.json"
                )
                generation_command = _selection_worker_command(
                    run_root=root,
                    result_path=generation_result,
                    seed=seed,
                    maze_count=maze_count,
                    generation=generation,
                    candidate_variant=candidate_variant,
                )

                def valid_generation(value: dict) -> bool:
                    common = (
                        value.get("kind") == "generation"
                        and value.get("run_root") == str(root)
                        and value.get("generation") == generation
                        and value.get("candidate_protocol_version")
                        == SELECTION_CANDIDATE_PROTOCOL_VERSION
                        and value.get("candidate_variant") == candidate_variant
                        and value.get("seed") == seed
                        and value.get("maze_count") == len(mazes)
                        and value.get("maze_fingerprints") == fingerprints
                        and isinstance(value.get("available"), bool)
                    )
                    if not common:
                        return False
                    actually_available = candidate_variant in available_variants
                    if value.get("available") is False:
                        return not actually_available
                    if not actually_available:
                        return False
                    expected_sources = SELECTION_PAIR_SOURCES[candidate_variant]
                    expected_hashes = tuple(
                        manifest["files"][source]["sha256"]
                        for source in expected_sources
                    )
                    return (
                        (value.get("chaser_source"), value.get("runner_source"))
                        == expected_sources
                        and (
                            value.get("chaser_sha256"),
                            value.get("runner_sha256"),
                        ) == expected_hashes
                        and _valid_metrics_payload(value.get("metrics"))
                    )

                generation_payload = _run_worker_until_result(
                    generation_result,
                    generation_command,
                    valid_generation,
                )
                if generation_payload["available"] is False:
                    continue
                summaries = _summaries_from_payload(
                    generation_payload["metrics"]
                )
                chaser_source = generation_payload["chaser_source"]
                runner_source = generation_payload["runner_source"]
                chaser_sha256 = generation_payload["chaser_sha256"]
                runner_sha256 = generation_payload["runner_sha256"]
            else:
                (
                    chaser,
                    runner,
                    chaser_source,
                    runner_source,
                    chaser_sha256,
                    runner_sha256,
                ) = resolve_generation_pair(
                    values,
                    manifest,
                    candidate_variant,
                )
                bundle = GenomeBundle(
                    chaser=chaser,
                    runner=runner,
                    label=f"gen{generation}-{candidate_variant}",
                    sensor_version=manifest.get(
                        "sensor_version", CURRENT_SENSOR_VERSION,
                    ),
                    legal_mask=True,
                    generation=generation,
                )
                summaries = evaluate_bundle(mazes, bundle, seed=seed)
            chaser_score, runner_score, key = _selection_scores(summaries)
            hard_gates = selection_gate_results(
                summaries,
                baseline_random_capture=baseline_random_capture,
            )
            candidate = {
                "key": (*key, generation, -variant_index),
                "generation": generation,
                "candidate_variant": candidate_variant,
                "equivalent_variants": [
                    candidate_variant,
                    *equivalent_variants[candidate_variant],
                ],
                "chaser_source": chaser_source,
                "runner_source": runner_source,
                "chaser_score": chaser_score,
                "runner_score": runner_score,
                "chaser_sha256": chaser_sha256,
                "runner_sha256": runner_sha256,
                "metrics": {
                    name: summary.to_dict()
                    for name, summary in summaries.items()
                },
                "hard_gates": hard_gates,
            }
            candidates.append(candidate)
            generation_floor = (
                key[0]
                if generation_floor is None
                else max(generation_floor, key[0])
            )
            if hard_gates["passed"] and (
                winner is None or candidate["key"] > winner["key"]
            ):
                winner = candidate
        if generation % 10 == 0 or generation == generations[-1]:
            print(
                f"[select-best] evaluated gen{generation}; "
                f"best-joint-floor={generation_floor:.3f}"
            )

    diagnostics = {
        "schema_version": 2,
        "suite_version": SUITE_VERSION,
        "selection_gate_policy": SELECTION_GATE_POLICY,
        "candidate_protocol_version": SELECTION_CANDIDATE_PROTOCOL_VERSION,
        "run_id": root.name,
        "selection_seed": seed,
        "maze_count": len(mazes),
        "maze_fingerprints": fingerprints,
        "formal_v3_chaser_vs_random_capture": baseline_random_capture,
        "evaluated_generations": generations,
        "passing_generations": sorted({
            candidate["generation"]
            for candidate in candidates
            if candidate["hard_gates"]["passed"]
        }),
        "passing_candidates": [
            {
                "generation": candidate["generation"],
                "candidate_variant": candidate["candidate_variant"],
            }
            for candidate in candidates
            if candidate["hard_gates"]["passed"]
        ],
        "candidates": candidates,
    }
    diagnostics_output = work_root / "selection-diagnostics.json"
    diagnostics_output.parent.mkdir(parents=True, exist_ok=True)
    _write_immutable_json(
        diagnostics,
        diagnostics_output,
        label="selection diagnostics",
    )
    if winner is None:
        raise SelectionGateError(
            "no generation passed the selection hard gates; selection not written"
        )
    metadata = {
        "schema_version": 2,
        "suite_version": SUITE_VERSION,
        "selection_gate_policy": SELECTION_GATE_POLICY,
        "candidate_protocol_version": SELECTION_CANDIDATE_PROTOCOL_VERSION,
        "run_id": root.name,
        "selection_seed": seed,
        "maze_count": len(mazes),
        "evaluated_generations": generations,
        "generation": winner["generation"],
        "candidate_variant": winner["candidate_variant"],
        "equivalent_variants": winner["equivalent_variants"],
        "chaser_source": winner["chaser_source"],
        "runner_source": winner["runner_source"],
        "chaser_sha256": winner["chaser_sha256"],
        "runner_sha256": winner["runner_sha256"],
        "chaser_score": winner["chaser_score"],
        "runner_score": winner["runner_score"],
        "joint_floor": winner["key"][0],
        "metrics": winner["metrics"],
        "hard_gates": winner["hard_gates"],
        "maze_fingerprints": diagnostics["maze_fingerprints"],
    }
    persist_frozen_selection(output, metadata)
    print(
        f"[select-best] selected compatible pair gen{metadata['generation']} "
        f"chaser={metadata['chaser_score']:.3f} "
        f"runner={metadata['runner_score']:.3f}"
    )
    return metadata


if __name__ == "__main__":
    _worker_main()
