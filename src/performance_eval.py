"""Independent behavior evaluation with rich, reproducible metrics."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from typing import Callable, Iterable

from src.checkpoint_io import (
    SELECTION_CANDIDATE_PROTOCOL_VERSION,
    SELECTION_PAIR_SOURCES,
    atomic_json_dump,
    load_checkpoints,
    load_committed_state,
    load_generation,
    load_neat_config,
    load_run_checkpoints,
    load_run_manifest,
)
from src.behavior_config import behavior_config_sha256
from src.controller import ActionDecision, controller_from_genome
from src.evaluation_suites import (
    DEVELOPMENT_SEED,
    FINAL_TEST_SEED,
    SELECTION_GATE_POLICY,
    SELECTION_SEED,
    SUITE_VERSION,
    make_final_suite,
    make_development_suite,
    make_selection_suite,
    maze_fingerprint,
)
from src.game_env import GameEnv
from src.maze import Maze
from src.policies import SeededRandomPolicy, route_greedy_action, stationary_action
from src.project_paths import LEGACY_CHECKPOINTS
from src.sensors import (
    CURRENT_SENSOR_VERSION,
    LEGACY_SENSOR_VERSION,
    allows_stationary_action,
)


Policy = Callable[[GameEnv], int | ActionDecision]
DEFAULT_EVAL_SEED = SELECTION_SEED


@dataclass(frozen=True)
class MatchResult:
    winner: str
    frame: int
    closest_distance: float
    final_distance: float
    chaser_wall_rate: float
    runner_wall_rate: float
    chaser_stagnation_rate: float
    runner_stagnation_rate: float
    chaser_visited_cells: int
    runner_visited_cells: int
    chaser_route_progress: float
    runner_route_progress: float
    chaser_recovery_triggers: int
    runner_recovery_triggers: int
    chaser_wall_event: bool
    runner_wall_event: bool
    chaser_abab_event: bool
    runner_abab_event: bool
    chaser_recovery_dependency: bool
    runner_recovery_dependency: bool
    chaser_blocked_30: bool
    runner_blocked_30: bool
    chaser_recovery_frames: int
    runner_recovery_frames: int
    chaser_max_recovery_frames: int
    runner_max_recovery_frames: int
    chaser_max_illegal_request_streak: int
    runner_max_illegal_request_streak: int
    chaser_max_actual_blocked_streak: int
    runner_max_actual_blocked_streak: int
    chaser_max_no_progress_frames: int
    runner_max_no_progress_frames: int


@dataclass(frozen=True)
class MatchSummary:
    games: int
    chaser_wins: int
    runner_wins: int
    mean_frames: float
    mean_closest_distance: float
    mean_final_distance: float
    chaser_wall_rate: float
    runner_wall_rate: float
    chaser_stagnation_rate: float
    runner_stagnation_rate: float
    chaser_visited_cells: float
    runner_visited_cells: float
    chaser_route_progress: float
    runner_route_progress: float
    chaser_wall_event_rate: float
    runner_wall_event_rate: float
    chaser_abab_event_rate: float
    runner_abab_event_rate: float
    chaser_recovery_dependency_rate: float
    runner_recovery_dependency_rate: float
    chaser_blocked_30_rate: float
    runner_blocked_30_rate: float
    chaser_recovery_frames: float
    runner_recovery_frames: float
    chaser_max_recovery_frames: int
    runner_max_recovery_frames: int
    chaser_max_illegal_request_streak: int
    runner_max_illegal_request_streak: int
    chaser_max_actual_blocked_streak: int
    runner_max_actual_blocked_streak: int
    chaser_max_no_progress_frames: int
    runner_max_no_progress_frames: int

    @property
    def chaser_capture_rate(self) -> float:
        return self.chaser_wins / self.games if self.games else 0.0

    @property
    def runner_survival_rate(self) -> float:
        return self.runner_wins / self.games if self.games else 0.0

    def to_dict(self) -> dict:
        value = asdict(self)
        value["capture_rate"] = self.chaser_capture_rate
        value["survival_rate"] = self.runner_survival_rate
        return value


@dataclass(frozen=True)
class GenomeBundle:
    chaser: object
    runner: object
    label: str
    sensor_version: str = CURRENT_SENSOR_VERSION
    legal_mask: bool = True
    generation: int | None = None


def _controller_policy(
        controller,
        role: str,
        *,
        sensor_version: str = CURRENT_SENSOR_VERSION,
        legal_mask: bool = True,
        ) -> Policy:
    def policy(env: GameEnv) -> ActionDecision:
        legal = (
            env.legal_actions(role, sensor_version=sensor_version)
            if legal_mask
            else None
        )
        return controller.decide(
            env.sense(role, sensor_version=sensor_version),
            legal,
            allow_stationary=allows_stationary_action(sensor_version),
        )

    return policy


def _stationary(env: GameEnv) -> int:
    return stationary_action(env, "runner")


def _seeded_random(seed: int, role: str = "runner") -> Policy:
    policy = SeededRandomPolicy(seed)
    return lambda env: policy(env, role)


def _route_greedy(env: GameEnv, role: str) -> int:
    return route_greedy_action(env, role)


def _decision(value: int | ActionDecision) -> ActionDecision:
    if isinstance(value, ActionDecision):
        return value
    action = int(value)
    return ActionDecision(action, action, False)


def run_match(
        chaser_policy: Policy,
        runner_policy: Policy,
        maze: Maze,
        *,
        chaser_sensor_version: str = CURRENT_SENSOR_VERSION,
        runner_sensor_version: str = CURRENT_SENSOR_VERSION,
        ) -> MatchResult:
    env = GameEnv(maze)
    env.sensor_versions = {
        "chaser": chaser_sensor_version,
        "runner": runner_sensor_version,
    }
    while not env.done:
        chaser_value = chaser_policy(env)
        runner_value = runner_policy(env)
        chaser_guarded = isinstance(chaser_value, ActionDecision)
        runner_guarded = isinstance(runner_value, ActionDecision)
        chaser = _decision(chaser_value)
        runner = _decision(runner_value)
        result = env.step(
            chaser.action,
            runner.action,
            chaser_attempted_wall=chaser.attempted_wall,
            runner_attempted_wall=runner.attempted_wall,
            chaser_requested_action=chaser.requested_action,
            runner_requested_action=runner.requested_action,
            chaser_guarded=chaser_guarded,
            runner_guarded=runner_guarded,
        )
    chaser_stats = env.telemetry_snapshot("chaser")
    runner_stats = env.telemetry_snapshot("runner")
    chaser_navigation = env.navigation_snapshot("chaser")
    runner_navigation = env.navigation_snapshot("runner")
    return MatchResult(
        winner=result.winner or "runner",
        frame=result.frame,
        closest_distance=float(chaser_stats["closest_route_distance"]),
        final_distance=float(chaser_stats["final_route_distance"]),
        chaser_wall_rate=float(chaser_stats["wall_rate"]),
        runner_wall_rate=float(runner_stats["wall_rate"]),
        chaser_stagnation_rate=float(chaser_stats["stagnation_rate"]),
        runner_stagnation_rate=float(runner_stats["stagnation_rate"]),
        chaser_visited_cells=int(chaser_stats["visited_cells"]),
        runner_visited_cells=int(runner_stats["visited_cells"]),
        chaser_route_progress=float(chaser_stats["route_progress"]),
        runner_route_progress=float(runner_stats["route_progress"]),
        chaser_recovery_triggers=int(chaser_navigation["recovery_triggers"]),
        runner_recovery_triggers=int(runner_navigation["recovery_triggers"]),
        chaser_wall_event=bool(chaser_navigation["wall_streak_events"]),
        runner_wall_event=bool(runner_navigation["wall_streak_events"]),
        chaser_abab_event=bool(chaser_navigation["abab_events"]),
        runner_abab_event=bool(runner_navigation["abab_events"]),
        chaser_recovery_dependency=bool(
            chaser_navigation["recovery_triggers"],
        ),
        runner_recovery_dependency=bool(
            runner_navigation["recovery_triggers"],
        ),
        chaser_blocked_30=(
            int(chaser_navigation["max_blocked_streak"]) >= 30
        ),
        runner_blocked_30=(
            int(runner_navigation["max_blocked_streak"]) >= 30
        ),
        chaser_recovery_frames=int(chaser_navigation["recovery_frames"]),
        runner_recovery_frames=int(runner_navigation["recovery_frames"]),
        chaser_max_recovery_frames=int(
            chaser_navigation["max_recovery_frames"],
        ),
        runner_max_recovery_frames=int(
            runner_navigation["max_recovery_frames"],
        ),
        chaser_max_illegal_request_streak=int(
            chaser_navigation["max_illegal_request_streak"],
        ),
        runner_max_illegal_request_streak=int(
            runner_navigation["max_illegal_request_streak"],
        ),
        chaser_max_actual_blocked_streak=int(
            chaser_navigation["max_blocked_streak"],
        ),
        runner_max_actual_blocked_streak=int(
            runner_navigation["max_blocked_streak"],
        ),
        chaser_max_no_progress_frames=int(
            chaser_navigation["max_no_progress_frames"],
        ),
        runner_max_no_progress_frames=int(
            runner_navigation["max_no_progress_frames"],
        ),
    )


def _mean(results: list[MatchResult], attribute: str) -> float:
    return (
        sum(float(getattr(result, attribute)) for result in results) / len(results)
        if results else 0.0
    )


def _maximum(results: list[MatchResult], attribute: str) -> int:
    return max(
        (int(getattr(result, attribute)) for result in results),
        default=0,
    )


def _evaluate_pair(
        mazes: Iterable[Maze],
        chaser_policy: Policy,
        runner_policy: Policy,
        *,
        chaser_sensor_version: str = CURRENT_SENSOR_VERSION,
        runner_sensor_version: str = CURRENT_SENSOR_VERSION,
        ) -> MatchSummary:
    results = [
        run_match(
            chaser_policy,
            runner_policy,
            maze,
            chaser_sensor_version=chaser_sensor_version,
            runner_sensor_version=runner_sensor_version,
        )
        for maze in mazes
    ]
    return MatchSummary(
        games=len(results),
        chaser_wins=sum(result.winner == "chaser" for result in results),
        runner_wins=sum(result.winner == "runner" for result in results),
        mean_frames=_mean(results, "frame"),
        mean_closest_distance=_mean(results, "closest_distance"),
        mean_final_distance=_mean(results, "final_distance"),
        chaser_wall_rate=_mean(results, "chaser_wall_rate"),
        runner_wall_rate=_mean(results, "runner_wall_rate"),
        chaser_stagnation_rate=_mean(results, "chaser_stagnation_rate"),
        runner_stagnation_rate=_mean(results, "runner_stagnation_rate"),
        chaser_visited_cells=_mean(results, "chaser_visited_cells"),
        runner_visited_cells=_mean(results, "runner_visited_cells"),
        chaser_route_progress=_mean(results, "chaser_route_progress"),
        runner_route_progress=_mean(results, "runner_route_progress"),
        chaser_wall_event_rate=_mean(results, "chaser_wall_event"),
        runner_wall_event_rate=_mean(results, "runner_wall_event"),
        chaser_abab_event_rate=_mean(results, "chaser_abab_event"),
        runner_abab_event_rate=_mean(results, "runner_abab_event"),
        chaser_recovery_dependency_rate=_mean(
            results, "chaser_recovery_dependency",
        ),
        runner_recovery_dependency_rate=_mean(
            results, "runner_recovery_dependency",
        ),
        chaser_blocked_30_rate=_mean(results, "chaser_blocked_30"),
        runner_blocked_30_rate=_mean(results, "runner_blocked_30"),
        chaser_recovery_frames=_mean(results, "chaser_recovery_frames"),
        runner_recovery_frames=_mean(results, "runner_recovery_frames"),
        chaser_max_recovery_frames=_maximum(
            results, "chaser_max_recovery_frames",
        ),
        runner_max_recovery_frames=_maximum(
            results, "runner_max_recovery_frames",
        ),
        chaser_max_illegal_request_streak=_maximum(
            results, "chaser_max_illegal_request_streak",
        ),
        runner_max_illegal_request_streak=_maximum(
            results, "runner_max_illegal_request_streak",
        ),
        chaser_max_actual_blocked_streak=_maximum(
            results, "chaser_max_actual_blocked_streak",
        ),
        runner_max_actual_blocked_streak=_maximum(
            results, "runner_max_actual_blocked_streak",
        ),
        chaser_max_no_progress_frames=_maximum(
            results, "chaser_max_no_progress_frames",
        ),
        runner_max_no_progress_frames=_maximum(
            results, "runner_max_no_progress_frames",
        ),
    )


def evaluate_bundle(
        mazes: Iterable[Maze],
        bundle: GenomeBundle,
        *,
        seed: int = DEFAULT_EVAL_SEED,
        historical: GenomeBundle | None = None,
        ) -> dict[str, MatchSummary]:
    mazes = list(mazes)
    cfg = load_neat_config()
    chaser_controller = controller_from_genome(bundle.chaser, cfg)
    runner_controller = controller_from_genome(bundle.runner, cfg)
    ai_chaser = _controller_policy(
        chaser_controller,
        "chaser",
        sensor_version=bundle.sensor_version,
        legal_mask=bundle.legal_mask,
    )
    ai_runner = _controller_policy(
        runner_controller,
        "runner",
        sensor_version=bundle.sensor_version,
        legal_mask=bundle.legal_mask,
    )
    bundle_versions = {
        "chaser_sensor_version": bundle.sensor_version,
        "runner_sensor_version": bundle.sensor_version,
    }
    summaries = {
        "ai_self_play": _evaluate_pair(
            mazes, ai_chaser, ai_runner, **bundle_versions,
        ),
        "chaser_vs_stationary": _evaluate_pair(
            mazes, ai_chaser, _stationary, **bundle_versions,
        ),
        "chaser_vs_random": _evaluate_pair(
            mazes, ai_chaser, _seeded_random(seed + 1),
            **bundle_versions,
        ),
        "route_greedy_vs_runner": _evaluate_pair(
            mazes, lambda env: _route_greedy(env, "chaser"), ai_runner,
            **bundle_versions,
        ),
        "route_greedy_vs_stationary": _evaluate_pair(
            mazes, lambda env: _route_greedy(env, "chaser"), _stationary,
            **bundle_versions,
        ),
    }
    if historical is not None:
        historical_chaser_controller = controller_from_genome(historical.chaser, cfg)
        historical_runner_controller = controller_from_genome(historical.runner, cfg)
        historical_chaser = _controller_policy(
            historical_chaser_controller,
            "chaser",
            sensor_version=historical.sensor_version,
            legal_mask=historical.legal_mask,
        )
        historical_runner = _controller_policy(
            historical_runner_controller,
            "runner",
            sensor_version=historical.sensor_version,
            legal_mask=historical.legal_mask,
        )
        summaries.update({
            "chaser_vs_historical_runner": _evaluate_pair(
                mazes, ai_chaser, historical_runner,
                chaser_sensor_version=bundle.sensor_version,
                runner_sensor_version=historical.sensor_version,
            ),
            "historical_chaser_vs_runner": _evaluate_pair(
                mazes, historical_chaser, ai_runner,
                chaser_sensor_version=historical.sensor_version,
                runner_sensor_version=bundle.sensor_version,
            ),
            "historical_self_play": _evaluate_pair(
                mazes, historical_chaser, historical_runner,
                chaser_sensor_version=historical.sensor_version,
                runner_sensor_version=historical.sensor_version,
            ),
        })
    return summaries


def bundle_from_run(run_root: str | Path) -> GenomeBundle:
    root = Path(run_root)
    selection_path = root / "metadata" / "selection.json"
    try:
        selection = json.loads(selection_path.read_text(encoding="utf-8"))
        generation = int(selection["generation"])
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError,
            TypeError, ValueError) as error:
        raise RuntimeError(f"selection metadata is invalid: {selection_path}") from error
    _mazes, chaser, runner, manifest = load_run_checkpoints(
        root,
        use_selected=True,
    )
    return GenomeBundle(
        chaser=chaser,
        runner=runner,
        label=f"selected-gen{generation}",
        sensor_version=manifest["sensor_version"],
        legal_mask=True,
        generation=generation,
    )


_bundle_from_run = bundle_from_run


def _legacy_bundle(use_best: bool) -> GenomeBundle:
    _maze, chaser, runner = load_checkpoints(
        use_best=use_best,
        ckpt_dir=LEGACY_CHECKPOINTS,
    )
    return GenomeBundle(
        chaser=chaser,
        runner=runner,
        label="legacy-best" if use_best else "legacy-final",
        sensor_version=LEGACY_SENSOR_VERSION,
        legal_mask=False,
    )


def persist_final_report(path: str | Path, report: dict) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    reservation = destination.with_name(f".{destination.name}.reservation")
    if destination.exists():
        raise FileExistsError(f"final evaluation already exists: {destination}")
    try:
        descriptor = os.open(
            reservation,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
        )
    except FileExistsError as error:
        raise FileExistsError(
            f"final evaluation is already running: {destination}"
        ) from error
    try:
        os.close(descriptor)
        if destination.exists():
            raise FileExistsError(f"final evaluation already exists: {destination}")
        atomic_json_dump(report, destination)
    finally:
        try:
            reservation.unlink()
        except FileNotFoundError:
            pass


def validate_final_selection(
        selection: dict,
        *,
        expected_run_id: str | None = None,
        ) -> None:
    if selection.get("schema_version") != 2:
        raise RuntimeError("final evaluation requires a frozen selection schema v2")
    if selection.get("hard_gates", {}).get("passed") is not True:
        raise RuntimeError("final evaluation requires passed selection hard gates")
    if selection.get("suite_version") != SUITE_VERSION:
        raise RuntimeError(
            f"final evaluation requires selection suite v{SUITE_VERSION}"
        )
    if (
            selection.get("candidate_protocol_version")
            != SELECTION_CANDIDATE_PROTOCOL_VERSION
            ):
        raise RuntimeError(
            "final evaluation requires selection candidate protocol "
            f"v{SELECTION_CANDIDATE_PROTOCOL_VERSION}"
        )
    candidate_variant = selection.get("candidate_variant")
    expected_sources = SELECTION_PAIR_SOURCES.get(candidate_variant)
    if (
            expected_sources is None
            or selection.get("chaser_source") != expected_sources[0]
            or selection.get("runner_source") != expected_sources[1]
            ):
        raise RuntimeError(
            "final evaluation requires explicit candidate variant and sources"
        )
    if selection.get("selection_gate_policy") != SELECTION_GATE_POLICY:
        raise RuntimeError(
            "final evaluation requires the current selection gate policy"
        )
    if (
        selection.get("selection_seed") != SELECTION_SEED
        or int(selection.get("maze_count", 0)) < 24
    ):
        raise RuntimeError("final evaluation requires the frozen 24-map selection suite")
    if (
            expected_run_id is not None
            and selection.get("run_id") != expected_run_id
            ):
        raise RuntimeError("final evaluation requires selection from the same run")


def _serialized(summaries: dict[str, MatchSummary]) -> dict:
    return {name: summary.to_dict() for name, summary in summaries.items()}


def run_final_evaluation(
        run_root: str | Path,
        *,
        maze_count: int = 48,
        seed: int = FINAL_TEST_SEED,
        ) -> dict:
    if seed != FINAL_TEST_SEED:
        raise ValueError(
            f"final schema v2 requires frozen seed {FINAL_TEST_SEED}"
        )
    root = Path(run_root).resolve()
    report_path = root / "evaluations" / "final.json"
    if report_path.exists():
        raise FileExistsError(f"final evaluation already exists: {report_path}")
    try:
        selection = json.loads(
            (root / "metadata" / "selection.json").read_text(encoding="utf-8")
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise RuntimeError("final evaluation requires frozen selection metadata") from error
    validate_final_selection(selection, expected_run_id=root.name)
    manifest = load_run_manifest(root, expected_run_id=root.name)
    expected_behavior = behavior_config_sha256(
        state_version=int(manifest["state_version"]),
        manifest_version=int(manifest["manifest_version"]),
    )
    if manifest.get("behavior_config_sha256") != expected_behavior:
        raise RuntimeError(
            "final evaluation requires the current behavior identity"
        )
    selected = bundle_from_run(root)
    legacy_final = _legacy_bundle(False)
    legacy_best = _legacy_bundle(True)
    mazes = make_final_suite(maze_count, seed=seed)
    candidate_variant = selection["candidate_variant"]
    report = {
        "schema_version": 2,
        "suite_version": SUITE_VERSION,
        "suite": "final-test",
        "seed": seed,
        "maze_count": len(mazes),
        "maze_fingerprints": [maze_fingerprint(maze) for maze in mazes],
        "selected_generation": selected.generation,
        "selected_pair": {
            "candidate_protocol_version": selection.get(
                "candidate_protocol_version", 1,
            ),
            "selection_gate_policy": selection["selection_gate_policy"],
            "candidate_variant": candidate_variant,
            "chaser_source": selection["chaser_source"],
            "runner_source": selection["runner_source"],
            "chaser_sha256": selection.get("chaser_sha256"),
            "runner_sha256": selection.get("runner_sha256"),
        },
        "selection_hard_gates": selection["hard_gates"],
        "selected": _serialized(
            evaluate_bundle(mazes, selected, seed=seed, historical=legacy_best)
        ),
        "legacy_final": _serialized(
            evaluate_bundle(mazes, legacy_final, seed=seed)
        ),
        "legacy_best": _serialized(
            evaluate_bundle(mazes, legacy_best, seed=seed)
        ),
    }
    persist_final_report(report_path, report)
    return report


def evaluate_checkpoints(
        maze_count: int = 12,
        seed: int = DEFAULT_EVAL_SEED,
        use_best: bool = False,
        ) -> dict[str, MatchSummary]:
    bundle = _legacy_bundle(use_best)
    mazes = make_selection_suite(maze_count, seed=seed)
    return evaluate_bundle(mazes, bundle, seed=seed)


def evaluate_run_generation(
        run_root: str | Path,
        *,
        generation: int,
        maze_count: int = 24,
        seed: int = DEVELOPMENT_SEED,
        sensor_version: str | None = None,
        ) -> dict[str, MatchSummary]:
    values, manifest = load_generation(run_root, generation)
    bundle = GenomeBundle(
        chaser=values["chaser_champion"],
        runner=values["runner_champion"],
        label=f"development-gen{generation}",
        sensor_version=(
            sensor_version
            if sensor_version is not None
            else manifest.get("sensor_version", CURRENT_SENSOR_VERSION)
        ),
        legal_mask=True,
        generation=generation,
    )
    mazes = make_development_suite(maze_count, seed=seed)
    return evaluate_bundle(mazes, bundle, seed=seed)


def run(
        maze_count: int = 12,
        seed: int = DEFAULT_EVAL_SEED,
        use_best: bool = False,
        ) -> dict[str, MatchSummary]:
    summaries = evaluate_checkpoints(maze_count, seed, use_best)
    checkpoint_kind = "best" if use_best else "final"
    print(
        f"[evaluate] checkpoint={checkpoint_kind} "
        f"selection maps={maze_count} seed={seed}"
    )
    print(
        "scenario                 games capture survive frames closest final "
        "C-wall R-wall C-stall R-stall C-cells R-cells"
    )
    for name, summary in summaries.items():
        print(
            f"{name:<24} {summary.games:>5} "
            f"{summary.chaser_capture_rate:>7.1%} "
            f"{summary.runner_survival_rate:>7.1%} "
            f"{summary.mean_frames:>6.1f} "
            f"{summary.mean_closest_distance:>7.1f} "
            f"{summary.mean_final_distance:>7.1f} "
            f"{summary.chaser_wall_rate:>6.1%} "
            f"{summary.runner_wall_rate:>6.1%} "
            f"{summary.chaser_stagnation_rate:>7.1%} "
            f"{summary.runner_stagnation_rate:>7.1%} "
            f"{summary.chaser_visited_cells:>7.1f} "
            f"{summary.runner_visited_cells:>7.1f}"
        )
    return summaries
