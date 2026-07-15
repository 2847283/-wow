"""每代进程隔离的 NEAT 训练监督器。

Windows 进程若在高频环境循环中异常终止，只重试尚未原子提交的当前代；
双种群、物种划分和两个随机源都从 training_state.pkl 恢复。
"""
import os
import pickle
import random
import subprocess
import sys

import neat

from config.game_config import GLOBAL_RNG, NEAT_CONFIG_PATH, NUM_MAZES
from src.maze import make_maze_set
from src.neat_evaluator import SelfPlayEvaluator
from src.training_loop import (
    CKPT,
    _ensure_ckpt_dir,
    _next_generation,
    _save_champion,
)


STATE_VERSION = 5
STATE_PATH = os.path.join(CKPT, "training_state.pkl")
MAX_GENERATION_RETRIES = 8


class PersistentCounter:
    """Pickle-safe replacement for NEAT's process-local itertools.count."""

    def __init__(self, start: int, step: int = 1):
        self.next_value = start
        self.step = step

    def __iter__(self):
        return self

    def __next__(self):
        value = self.next_value
        self.next_value += self.step
        return value

    def snapshot(self):
        return self.next_value, self.step


def _suppress_windows_crash_dialogs() -> None:
    """Keep a crashing worker non-interactive so the supervisor can retry.

    Windows otherwise shows a modal ``python.exe - Application Error`` box for
    native access violations. That dialog blocks ``subprocess.run`` even though
    this process is intentionally disposable and its state is not committed.
    """
    if os.name != "nt":
        return
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetErrorMode.restype = ctypes.c_uint
    kernel32.SetErrorMode.argtypes = (ctypes.c_uint,)
    kernel32.SetErrorMode.restype = ctypes.c_uint
    no_dialog_flags = 0x0001 | 0x0002 | 0x8000
    kernel32.SetErrorMode(kernel32.GetErrorMode() | no_dialog_flags)


def _config(path: str) -> neat.Config:
    return neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        path,
    )


def _population_state(population: neat.Population):
    return population.population, population.species, population.generation


def _node_indexer_state(cfg: neat.Config):
    """Return the pickle-safe state of the shared NEAT node-key counter."""
    indexer = cfg.genome_config.node_indexer
    if indexer is None:
        return None
    if not isinstance(indexer, PersistentCounter):
        raise TypeError(f"unexpected node indexer: {type(indexer)!r}")
    return indexer.snapshot()


def _restore_node_indexer(cfg: neat.Config, state, populations) -> None:
    if state is None:
        node_keys = (
            key
            for population in populations
            for genome in population.population.values()
            for key in genome.nodes
        )
        state = (max(node_keys, default=-1) + 1, 1)
    cfg.genome_config.node_indexer = PersistentCounter(*state)


def _atomic_pickle(value, path: str) -> None:
    temp_path = path + ".tmp"
    with open(temp_path, "wb") as handle:
        pickle.dump(value, handle, protocol=pickle.HIGHEST_PROTOCOL)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp_path, path)


def _load_state(path: str = STATE_PATH):
    with open(path, "rb") as handle:
        state = pickle.load(handle)
    if state.get("version") != STATE_VERSION:
        raise ValueError(f"不支持的训练状态版本: {state.get('version')!r}")
    return state


def _initialize_state(neat_config_path: str, seed: int, path: str) -> dict:
    random.seed(seed)
    GLOBAL_RNG.seed(seed)
    cfg = _config(neat_config_path)
    ckpt = _ensure_ckpt_dir()

    mazes = make_maze_set(NUM_MAZES, seed=GLOBAL_RNG.random())
    _atomic_pickle(
        {"mazes": mazes, "seed": seed},
        os.path.join(ckpt, "mazes.pkl"),
    )
    chaser_pop = neat.Population(cfg)
    runner_pop = neat.Population(cfg)
    state = {
        "version": STATE_VERSION,
        "seed": seed,
        "neat_config_path": os.path.abspath(neat_config_path),
        "next_generation": 0,
        "chaser_population": _population_state(chaser_pop),
        "runner_population": _population_state(runner_pop),
        "chaser_innovation_tracker": chaser_pop.reproduction.innovation_tracker,
        "runner_innovation_tracker": runner_pop.reproduction.innovation_tracker,
        "node_indexer_state": _node_indexer_state(cfg),
        "python_random_state": random.getstate(),
        "global_rng_state": GLOBAL_RNG.getstate(),
    }
    _atomic_pickle(state, path)
    print(f"[train-safe] 初始化 seed={seed} state={path}")
    return state


def run_one_generation(path: str = STATE_PATH) -> None:
    """子进程入口：评估并原子提交恰好一代。"""
    state = _load_state(path)
    random.setstate(state["python_random_state"])
    GLOBAL_RNG.setstate(state["global_rng_state"])
    cfg = _config(state["neat_config_path"])
    generation = state["next_generation"]

    # Rotate the small training set every generation. The RNG state belongs to
    # the atomic checkpoint, so a failed worker regenerates the identical set.
    maze_seed = GLOBAL_RNG.random()
    mazes = make_maze_set(NUM_MAZES, seed=maze_seed)
    _atomic_pickle(
        {"mazes": mazes, "seed": maze_seed, "generation": generation},
        os.path.join(CKPT, "mazes.pkl"),
    )
    chaser_pop = neat.Population(cfg, initial_state=state["chaser_population"])
    runner_pop = neat.Population(cfg, initial_state=state["runner_population"])
    chaser_pop.reproduction.innovation_tracker = state[
        "chaser_innovation_tracker"
    ]
    runner_pop.reproduction.innovation_tracker = state[
        "runner_innovation_tracker"
    ]
    _restore_node_indexer(
        cfg,
        state["node_indexer_state"],
        (chaser_pop, runner_pop),
    )
    evaluator = SelfPlayEvaluator(mazes, cfg, rng=GLOBAL_RNG, strict=True)

    chasers = list(chaser_pop.population.values())
    runners = list(runner_pop.population.values())
    evaluator.evaluate_generation(chasers, runners)
    chaser_best = max(genome.fitness for genome in chasers)
    runner_best = max(genome.fitness for genome in runners)
    print(
        f"[Gen {generation}] 追方最佳={chaser_best:.1f} "
        f"跑方最佳={runner_best:.1f}"
    )

    for role, genomes in (("chaser", chasers), ("runner", runners)):
        _save_champion(
            genomes,
            os.path.join(CKPT, f"{role}_gen{generation}.pkl"),
        )
        _save_champion(genomes, os.path.join(CKPT, f"{role}_final.pkl"))

    _next_generation(chaser_pop, cfg)
    _next_generation(runner_pop, cfg)
    next_state = {
        **state,
        "next_generation": generation + 1,
        "chaser_population": _population_state(chaser_pop),
        "runner_population": _population_state(runner_pop),
        "chaser_innovation_tracker": chaser_pop.reproduction.innovation_tracker,
        "runner_innovation_tracker": runner_pop.reproduction.innovation_tracker,
        "node_indexer_state": _node_indexer_state(cfg),
        "python_random_state": random.getstate(),
        "global_rng_state": GLOBAL_RNG.getstate(),
    }
    _atomic_pickle(next_state, path)


def run(
        generations: int = 100,
        neat_config_path: str = NEAT_CONFIG_PATH,
        seed: int | None = None,
        state_path: str = STATE_PATH,
        ) -> None:
    """监督短生命周期 worker，失败时从最后原子状态重试。"""
    if generations < 1:
        raise ValueError("generations 必须至少为 1")
    actual_seed = seed if seed is not None else random.SystemRandom().randrange(2**63)
    expected_config = os.path.abspath(neat_config_path)

    try:
        state = _load_state(state_path)
        reusable = (
            state["seed"] == actual_seed
            and state["neat_config_path"] == expected_config
            and state["next_generation"] < generations
        )
    except (FileNotFoundError, EOFError, pickle.UnpicklingError, ValueError):
        reusable = False
        state = None

    if not reusable:
        state = _initialize_state(expected_config, actual_seed, state_path)
    else:
        print(
            f"[train-safe] 从 gen{state['next_generation']} 恢复 "
            f"seed={actual_seed}"
        )

    retries = 0
    while state["next_generation"] < generations:
        generation = state["next_generation"]
        env = os.environ.copy()
        env["PYTHONFAULTHANDLER"] = "1"
        completed = subprocess.run(
            [
                sys.executable,
                "-u",
                "-m",
                "src.resilient_training",
                "--worker",
                os.path.abspath(state_path),
            ],
            cwd=os.path.dirname(os.path.dirname(__file__)),
            env=env,
            check=False,
        )
        if completed.returncode != 0:
            retries += 1
            print(
                f"[train-safe] gen{generation} worker 退出码 "
                f"{completed.returncode}，重试 {retries}/{MAX_GENERATION_RETRIES}"
            )
            if retries >= MAX_GENERATION_RETRIES:
                raise RuntimeError(f"gen{generation} 连续失败，停止训练")
            continue

        state = _load_state(state_path)
        if state["next_generation"] != generation + 1:
            raise RuntimeError("worker 未提交预期的下一代状态")
        retries = 0

    print(
        f"[train-safe] 完成 {generations} 个已评估世代；"
        f"final 来自 gen{generations - 1}"
    )


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        _suppress_windows_crash_dialogs()
        run_one_generation(sys.argv[2])
    else:
        raise SystemExit("仅供监督器以 --worker STATE_PATH 调用")
