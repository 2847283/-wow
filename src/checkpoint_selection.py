"""Select validated best checkpoints without changing *_final semantics."""
import json
import os
import pickle

from src.controller import controller_from_genome
from src.checkpoint_io import load_neat_config
from src.maze import make_maze_set
from src.performance_eval import (
    _controller_policy,
    _evaluate_pair,
    _route_greedy,
    _seeded_random,
    _stationary,
)
from src.training_loop import CKPT


def _load(path: str):
    with open(path, "rb") as handle:
        return pickle.load(handle)


def _atomic_pickle(value, path: str) -> None:
    temporary = path + ".tmp"
    with open(temporary, "wb") as handle:
        pickle.dump(value, handle, protocol=pickle.HIGHEST_PROTOCOL)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _atomic_json(value, path: str) -> None:
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _completed_generation_count() -> int:
    state = _load(os.path.join(CKPT, "training_state.pkl"))
    return state["next_generation"]


def select_best(
        maze_count: int = 12,
        seed: int = 20260714,
        generation_count: int | None = None,
        ) -> dict:
    """Validate every completed generation and persist the best role genomes."""
    if maze_count < 1:
        raise ValueError("maze_count 必须至少为 1")
    completed = _completed_generation_count()
    count = completed if generation_count is None else min(
        generation_count, completed,
    )
    if count < 1:
        raise ValueError("没有已完成的世代可供选择")

    cfg = load_neat_config()
    mazes = make_maze_set(maze_count, seed=seed)
    best_chaser = None
    best_chaser_key = None
    best_chaser_metrics = None
    best_runner = None
    best_runner_key = None
    best_runner_metrics = None

    for generation in range(count):
        chaser = _load(os.path.join(CKPT, f"chaser_gen{generation}.pkl"))
        runner = _load(os.path.join(CKPT, f"runner_gen{generation}.pkl"))

        chaser_controller = controller_from_genome(chaser, cfg)
        chaser_policy = _controller_policy(chaser_controller, "chaser")
        stationary = _evaluate_pair(mazes, chaser_policy, _stationary)
        random_runner = _evaluate_pair(
            mazes, chaser_policy, _seeded_random(seed + 1),
        )
        chaser_key = (
            stationary.chaser_wins + random_runner.chaser_wins,
            -(stationary.mean_closest_distance + random_runner.mean_closest_distance),
            -(stationary.mean_frames + random_runner.mean_frames),
        )
        if best_chaser_key is None or chaser_key > best_chaser_key:
            best_chaser_key = chaser_key
            best_chaser = (generation, chaser)
            best_chaser_metrics = {
                "stationary_captures": stationary.chaser_wins,
                "random_captures": random_runner.chaser_wins,
                "stationary_mean_frame": stationary.mean_frames,
                "random_mean_frame": random_runner.mean_frames,
                "stationary_closest": stationary.mean_closest_distance,
                "random_closest": random_runner.mean_closest_distance,
            }

        runner_controller = controller_from_genome(runner, cfg)
        runner_policy = _controller_policy(runner_controller, "runner")
        route_match = _evaluate_pair(
            mazes, lambda env: _route_greedy(env, "chaser"), runner_policy,
        )
        runner_key = (
            route_match.runner_wins,
            route_match.mean_frames,
            route_match.mean_closest_distance,
        )
        if best_runner_key is None or runner_key > best_runner_key:
            best_runner_key = runner_key
            best_runner = (generation, runner)
            best_runner_metrics = {
                "route_greedy_survivals": route_match.runner_wins,
                "route_greedy_mean_frame": route_match.mean_frames,
                "route_greedy_closest": route_match.mean_closest_distance,
            }

        if generation % 10 == 0 or generation + 1 == count:
            print(f"[select-best] validated gen{generation}/{count - 1}")

    chaser_generation, chaser_genome = best_chaser
    runner_generation, runner_genome = best_runner
    _atomic_pickle(chaser_genome, os.path.join(CKPT, "chaser_best.pkl"))
    _atomic_pickle(runner_genome, os.path.join(CKPT, "runner_best.pkl"))
    metadata = {
        "validation_seed": seed,
        "maze_count": maze_count,
        "evaluated_generations": count,
        "chaser_generation": chaser_generation,
        "chaser_metrics": best_chaser_metrics,
        "runner_generation": runner_generation,
        "runner_metrics": best_runner_metrics,
    }
    _atomic_json(metadata, os.path.join(CKPT, "best_checkpoints.json"))
    print(
        f"[select-best] chaser=gen{chaser_generation} "
        f"runner=gen{runner_generation}"
    )
    return metadata
