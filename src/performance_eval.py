"""Independent behavior evaluation with rich, reproducible metrics."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
from typing import Callable, Iterable

from src.checkpoint_io import (
    atomic_json_dump,
    load_checkpoints,
    load_committed_state,
    load_generation,
    load_neat_config,
)
from src.controller import ActionDecision, controller_from_genome
from src.evaluation_suites import (
    FINAL_TEST_SEED,
    SELECTION_SEED,
    make_final_suite,
    make_selection_suite,
    maze_fingerprint,
)
from src.game_env import GameEnv
from src.maze import Maze
from src.policies import SeededRandomPolicy, route_greedy_action, stationary_action
from src.project_paths import LEGACY_CHECKPOINTS
from src.sensors import CURRENT_SENSOR_VERSION, LEGACY_SENSOR_VERSION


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
        legal = env.legal_actions(role) if legal_mask else None
        return controller.decide(
            env.sense(role, sensor_version=sensor_version),
            legal,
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


def run_match(chaser_policy: Policy, runner_policy: Policy, maze: Maze) -> MatchResult:
    env = GameEnv(maze)
    while not env.done:
        chaser = _decision(chaser_policy(env))
        runner = _decision(runner_policy(env))
        result = env.step(
            chaser.action,
            runner.action,
            chaser_attempted_wall=chaser.attempted_wall,
            runner_attempted_wall=runner.attempted_wall,
        )
    chaser_stats = env.telemetry_snapshot("chaser")
    runner_stats = env.telemetry_snapshot("runner")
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
    )


def _mean(results: list[MatchResult], attribute: str) -> float:
    return (
        sum(float(getattr(result, attribute)) for result in results) / len(results)
        if results else 0.0
    )


def _evaluate_pair(
        mazes: Iterable[Maze],
        chaser_policy: Policy,
        runner_policy: Policy,
        ) -> MatchSummary:
    results = [run_match(chaser_policy, runner_policy, maze) for maze in mazes]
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
    summaries = {
        "ai_self_play": _evaluate_pair(mazes, ai_chaser, ai_runner),
        "chaser_vs_stationary": _evaluate_pair(mazes, ai_chaser, _stationary),
        "chaser_vs_random": _evaluate_pair(
            mazes, ai_chaser, _seeded_random(seed + 1),
        ),
        "route_greedy_vs_runner": _evaluate_pair(
            mazes, lambda env: _route_greedy(env, "chaser"), ai_runner,
        ),
        "route_greedy_vs_stationary": _evaluate_pair(
            mazes, lambda env: _route_greedy(env, "chaser"), _stationary,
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
            ),
            "historical_chaser_vs_runner": _evaluate_pair(
                mazes, historical_chaser, ai_runner,
            ),
            "historical_self_play": _evaluate_pair(
                mazes, historical_chaser, historical_runner,
            ),
        })
    return summaries


def _bundle_from_run(run_root: str | Path) -> GenomeBundle:
    root = Path(run_root)
    selection_path = root / "metadata" / "selection.json"
    try:
        selection = json.loads(selection_path.read_text(encoding="utf-8"))
        generation = int(selection["generation"])
    except (OSError, UnicodeError, json.JSONDecodeError, KeyError,
            TypeError, ValueError) as error:
        raise RuntimeError(f"selection metadata is invalid: {selection_path}") from error
    values, manifest = load_generation(root, generation)
    chaser_hash = manifest["files"]["chaser_champion"]["sha256"]
    runner_hash = manifest["files"]["runner_champion"]["sha256"]
    if (
        selection.get("chaser_sha256") != chaser_hash
        or selection.get("runner_sha256") != runner_hash
    ):
        raise RuntimeError("selection checksums no longer match committed champions")
    return GenomeBundle(
        chaser=values["chaser_champion"],
        runner=values["runner_champion"],
        label=f"selected-gen{generation}",
        sensor_version=manifest["sensor_version"],
        legal_mask=True,
        generation=generation,
    )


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


def _serialized(summaries: dict[str, MatchSummary]) -> dict:
    return {name: summary.to_dict() for name, summary in summaries.items()}


def run_final_evaluation(
        run_root: str | Path,
        *,
        maze_count: int = 48,
        seed: int = FINAL_TEST_SEED,
        ) -> dict:
    root = Path(run_root).resolve()
    report_path = root / "evaluations" / "final.json"
    if report_path.exists():
        raise FileExistsError(f"final evaluation already exists: {report_path}")
    selected = _bundle_from_run(root)
    legacy_final = _legacy_bundle(False)
    legacy_best = _legacy_bundle(True)
    mazes = make_final_suite(maze_count, seed=seed)
    report = {
        "schema_version": 1,
        "suite": "final-test",
        "seed": seed,
        "maze_count": len(mazes),
        "maze_fingerprints": [maze_fingerprint(maze) for maze in mazes],
        "selected_generation": selected.generation,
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
