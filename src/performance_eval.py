"""训练产物的无头表现评估：只使用未参与训练的 held-out 迷宫。"""
from collections.abc import Callable, Iterable
from dataclasses import dataclass
import math
import random

from src.game_env import ACTIONS, GameEnv
from src.maze import Maze, make_maze_set
from src.controller import controller_from_genome
from src.checkpoint_io import load_checkpoints, load_neat_config


Policy = Callable[[GameEnv], int]
DEFAULT_EVAL_SEED = 20260714


@dataclass(frozen=True)
class MatchSummary:
    games: int
    chaser_wins: int
    runner_wins: int
    mean_frames: float
    mean_closest_distance: float
    mean_final_distance: float

    @property
    def chaser_capture_rate(self) -> float:
        return self.chaser_wins / self.games if self.games else 0.0

    @property
    def runner_survival_rate(self) -> float:
        return self.runner_wins / self.games if self.games else 0.0


def _controller_policy(controller, role: str) -> Policy:
    return lambda env: controller.act(env.sense(role))


def _stationary(_env: GameEnv) -> int:
    return 0


def _seeded_random(seed: int) -> Policy:
    rng = random.Random(seed)
    return lambda _env: rng.randrange(len(ACTIONS))


def _route_greedy(env: GameEnv, role: str) -> int:
    """Follow the same navigable waypoint exposed to the neural network."""
    route_dx, route_dy = env.sense(role)[-3:-1]
    if abs(route_dx) >= abs(route_dy):
        return 4 if route_dx > 0.0 else (3 if route_dx < 0.0 else 0)
    return 2 if route_dy > 0.0 else (1 if route_dy < 0.0 else 0)


@dataclass(frozen=True)
class MatchResult:
    winner: str
    frame: int
    closest_distance: float
    final_distance: float


def _distance(env: GameEnv) -> float:
    return math.hypot(
        env.chaser.x - env.runner.x,
        env.chaser.y - env.runner.y,
    )


def run_match(chaser_policy: Policy, runner_policy: Policy, maze: Maze) -> MatchResult:
    env = GameEnv(maze)
    closest_distance = _distance(env)
    while not env.done:
        result = env.step(chaser_policy(env), runner_policy(env))
        closest_distance = min(closest_distance, _distance(env))
    return MatchResult(
        winner=result.winner or "runner",
        frame=result.frame,
        closest_distance=closest_distance,
        final_distance=_distance(env),
    )


def _evaluate_pair(
        mazes: Iterable[Maze], chaser_policy: Policy, runner_policy: Policy,
        ) -> MatchSummary:
    results = [run_match(chaser_policy, runner_policy, maze) for maze in mazes]
    chaser_wins = sum(result.winner == "chaser" for result in results)
    runner_wins = sum(result.winner == "runner" for result in results)
    mean_frames = sum(result.frame for result in results) / len(results) if results else 0.0
    mean_closest = (
        sum(result.closest_distance for result in results) / len(results)
        if results else 0.0
    )
    mean_final = (
        sum(result.final_distance for result in results) / len(results)
        if results else 0.0
    )
    return MatchSummary(
        len(results), chaser_wins, runner_wins, mean_frames,
        mean_closest, mean_final,
    )


def evaluate_checkpoints(
        maze_count: int = 12, seed: int = DEFAULT_EVAL_SEED,
        use_best: bool = False,
        ) -> dict[str, MatchSummary]:
    """在固定 held-out 迷宫上评估双 champion 和三个可解释基线。"""
    if maze_count < 1:
        raise ValueError("maze_count 必须至少为 1")

    _, chaser_genome, runner_genome = load_checkpoints(use_best=use_best)
    cfg = load_neat_config()
    chaser_controller = controller_from_genome(chaser_genome, cfg)
    runner_controller = controller_from_genome(runner_genome, cfg)
    ai_chaser = _controller_policy(chaser_controller, "chaser")
    ai_runner = _controller_policy(runner_controller, "runner")
    mazes = make_maze_set(maze_count, seed=seed)

    return {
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


def run(
        maze_count: int = 12, seed: int = DEFAULT_EVAL_SEED,
        use_best: bool = False,
        ) -> dict[str, MatchSummary]:
    summaries = evaluate_checkpoints(
        maze_count=maze_count, seed=seed, use_best=use_best,
    )
    checkpoint_kind = "best" if use_best else "final"
    print(
        f"[evaluate] checkpoint={checkpoint_kind} "
        f"held-out mazes={maze_count} seed={seed}"
    )
    print("scenario                 games  C-win  capture  mean-frame  closest  final-dist")
    for name, summary in summaries.items():
        print(
            f"{name:<24} {summary.games:>5} {summary.chaser_wins:>6} "
            f"{summary.chaser_capture_rate:>7.1%} {summary.mean_frames:>11.1f} "
            f"{summary.mean_closest_distance:>8.1f} "
            f"{summary.mean_final_distance:>10.1f}"
        )
    return summaries
