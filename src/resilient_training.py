"""Crash-resilient NEAT training with isolated, transactional runs."""
from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import version as package_version
import os
from pathlib import Path
import random
import subprocess
import sys
from typing import Callable

import neat

from config.game_config import (
    GLOBAL_RNG,
    HALL_OF_FAME_SIZE,
    NEAT_CONFIG_PATH,
    NUM_MAZES,
)
from src.checkpoint_io import (
    CheckpointCompatibilityError,
    commit_snapshot,
    load_committed_state,
    sha256_file,
)
from src.evaluation_suites import make_training_suite
from src.neat_evaluator import SelfPlayEvaluator
from src.project_paths import LEGACY_CHECKPOINTS, PROJECT_ROOT, RUNS_ROOT
from src.run_layout import (
    RunPaths,
    TrainingLock,
    mark_latest,
    migrate_legacy_checkpoints,
    resolve_run_paths,
)
from src.training_loop import _next_generation
from src.sensors import CURRENT_SENSOR_VERSION


STATE_VERSION = 8
SENSOR_VERSION = CURRENT_SENSOR_VERSION
MAX_GENERATION_RETRIES = 8
GENERATION_TIMEOUT_SECONDS = 300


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


@dataclass(frozen=True)
class ResumeDecision:
    seed: int
    next_generation: int
    complete: bool
    state: dict
    manifest: dict


def suppress_windows_crash_dialogs() -> None:
    """Keep native Python faults non-interactive while preserving exit codes."""
    if os.name != "nt":
        return
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetErrorMode.restype = ctypes.c_uint
    kernel32.SetErrorMode.argtypes = (ctypes.c_uint,)
    kernel32.SetErrorMode.restype = ctypes.c_uint
    # SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX
    kernel32.SetErrorMode(kernel32.GetErrorMode() | 0x0001 | 0x0002 | 0x8000)


# Backward-compatible private name used by earlier callers.
_suppress_windows_crash_dialogs = suppress_windows_crash_dialogs


def _neat_version() -> str:
    return package_version("neat-python")


def _config(path: str | Path) -> neat.Config:
    return neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        str(path),
    )


def _population_state(population: neat.Population):
    return population.population, population.species, population.generation


def _node_indexer_state(cfg: neat.Config):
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


def _metadata(state: dict) -> dict:
    return {
        "state_version": state["version"],
        "run_id": state["run_id"],
        "seed": state["seed"],
        "neat_version": state["neat_version"],
        "config_sha256": state["config_sha256"],
        "sensor_version": state["sensor_version"],
    }


def _load_state(path: str | Path, **expectations) -> tuple[dict, dict]:
    return load_committed_state(path, **expectations)


def _validate_resume(
        state_path: str | Path,
        *,
        generations: int,
        seed: int | None,
        expected_config_sha256: str,
        expected_neat_version: str,
        ) -> ResumeDecision:
    state, manifest = _load_state(
        state_path,
        expected_state_version=STATE_VERSION,
        expected_seed=seed,
        expected_neat_version=expected_neat_version,
        expected_config_sha256=expected_config_sha256,
        expected_sensor_version=SENSOR_VERSION,
    )
    actual_seed = manifest["seed"]
    next_generation = manifest["next_generation"]
    return ResumeDecision(
        seed=actual_seed,
        next_generation=next_generation,
        complete=next_generation >= generations,
        state=state,
        manifest=manifest,
    )


def _initialize_state(
        paths: RunPaths,
        *,
        neat_config_path: str | Path,
        seed: int,
        ) -> tuple[dict, dict]:
    config_path = Path(neat_config_path).resolve()
    random.seed(seed)
    GLOBAL_RNG.seed(seed)
    cfg = _config(config_path)
    initial_maze_seed = GLOBAL_RNG.random()
    mazes = make_training_suite(NUM_MAZES, seed=initial_maze_seed)
    chaser_pop = neat.Population(cfg)
    runner_pop = neat.Population(cfg)
    state = {
        "version": STATE_VERSION,
        "run_id": paths.root.name,
        "seed": seed,
        "neat_version": _neat_version(),
        "neat_config_path": str(config_path),
        "config_sha256": sha256_file(config_path),
        "sensor_version": SENSOR_VERSION,
        "next_generation": 0,
        "chaser_population": _population_state(chaser_pop),
        "runner_population": _population_state(runner_pop),
        "chaser_innovation_tracker": chaser_pop.reproduction.innovation_tracker,
        "runner_innovation_tracker": runner_pop.reproduction.innovation_tracker,
        "node_indexer_state": _node_indexer_state(cfg),
        "python_random_state": random.getstate(),
        "global_rng_state": GLOBAL_RNG.getstate(),
        "hall_of_fame": {"chaser": [], "runner": []},
    }
    manifest = commit_snapshot(
        run_root=paths.root,
        state_path=paths.state_path,
        metadata=_metadata(state),
        generation=-1,
        next_generation=0,
        state=state,
        mazes={
            "mazes": mazes,
            "seed": initial_maze_seed,
            "generation": -1,
        },
    )
    print(f"[train-safe] initialized run={paths.root.name} seed={seed}")
    return state, manifest


def _evaluated_champion(genomes):
    evaluated = [genome for genome in genomes if genome.fitness is not None]
    if not evaluated:
        raise ValueError("cannot save a champion without evaluated genomes")
    return max(evaluated, key=lambda genome: genome.fitness)


def _updated_hall_of_fame(state: dict, generation: int, chaser, runner) -> dict:
    # The behavior-aware evaluator later consumes this bounded pool.  Persist
    # it now so checkpoint semantics remain stable while that evaluator lands.
    limit = HALL_OF_FAME_SIZE
    existing = state.get("hall_of_fame", {"chaser": [], "runner": []})
    return {
        "chaser": (existing.get("chaser", []) + [(generation, chaser)])[-limit:],
        "runner": (existing.get("runner", []) + [(generation, runner)])[-limit:],
    }


def run_one_generation(path: str | Path) -> None:
    """Worker entry point: evaluate and atomically commit exactly one generation."""
    state_path = Path(path).resolve()
    state, manifest = _load_state(
        state_path,
        expected_state_version=STATE_VERSION,
        expected_sensor_version=SENSOR_VERSION,
    )
    config_path = Path(state["neat_config_path"])
    if sha256_file(config_path) != state["config_sha256"]:
        raise CheckpointCompatibilityError("NEAT config checksum changed")

    random.setstate(state["python_random_state"])
    GLOBAL_RNG.setstate(state["global_rng_state"])
    cfg = _config(config_path)
    generation = manifest["next_generation"]
    maze_seed = GLOBAL_RNG.random()
    mazes = make_training_suite(NUM_MAZES, seed=maze_seed)

    chaser_pop = neat.Population(cfg, initial_state=state["chaser_population"])
    runner_pop = neat.Population(cfg, initial_state=state["runner_population"])
    chaser_pop.reproduction.innovation_tracker = state[
        "chaser_innovation_tracker"
    ]
    runner_pop.reproduction.innovation_tracker = state[
        "runner_innovation_tracker"
    ]
    _restore_node_indexer(cfg, state["node_indexer_state"], (chaser_pop, runner_pop))
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        rng=GLOBAL_RNG,
        strict=True,
        hall_of_fame=state.get("hall_of_fame"),
    )
    chasers = list(chaser_pop.population.values())
    runners = list(runner_pop.population.values())
    evaluator.evaluate_generation(chasers, runners)
    chaser_champion = _evaluated_champion(chasers)
    runner_champion = _evaluated_champion(runners)
    print(
        f"[Gen {generation}] chaser={chaser_champion.fitness:.1f} "
        f"runner={runner_champion.fitness:.1f}"
    )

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
        "hall_of_fame": _updated_hall_of_fame(
            state, generation, chaser_champion, runner_champion,
        ),
    }
    commit_snapshot(
        run_root=state_path.parent,
        state_path=state_path,
        metadata=_metadata(next_state),
        generation=generation,
        next_generation=generation + 1,
        state=next_state,
        mazes={
            "mazes": mazes,
            "seed": maze_seed,
            "generation": generation,
        },
        chaser=chaser_champion,
        runner=runner_champion,
    )


def _run_worker_loop(
        *,
        state_path: str | Path,
        generations: int,
        launch: Callable = subprocess.run,
        ) -> None:
    retries = 0
    state_path = Path(state_path).resolve()
    while True:
        state, _manifest = _load_state(state_path)
        generation = state["next_generation"]
        if generation >= generations:
            return
        environment = os.environ.copy()
        environment["PYTHONFAULTHANDLER"] = "1"
        try:
            completed = launch(
                [
                    sys.executable,
                    "-u",
                    "-m",
                    "src.resilient_training",
                    "--worker",
                    str(state_path),
                ],
                cwd=str(PROJECT_ROOT),
                env=environment,
                check=False,
                timeout=GENERATION_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            retries += 1
            print(
                f"[train-safe] gen{generation} worker exceeded "
                f"{GENERATION_TIMEOUT_SECONDS}s; retry "
                f"{retries}/{MAX_GENERATION_RETRIES}"
            )
            if retries >= MAX_GENERATION_RETRIES:
                raise RuntimeError(
                    f"gen{generation} timed out "
                    f"{MAX_GENERATION_RETRIES} consecutive times"
                )
            continue
        if completed.returncode != 0:
            retries += 1
            print(
                f"[train-safe] gen{generation} worker exit "
                f"{completed.returncode}; retry {retries}/{MAX_GENERATION_RETRIES}"
            )
            if retries >= MAX_GENERATION_RETRIES:
                raise RuntimeError(
                    f"gen{generation} failed {MAX_GENERATION_RETRIES} consecutive times"
                )
            continue
        committed, _manifest = _load_state(state_path)
        if committed["next_generation"] != generation + 1:
            raise RuntimeError("worker did not commit the expected next generation")
        retries = 0
        if committed["next_generation"] >= generations:
            return


def _ensure_legacy_preserved(
        legacy_dir: Path = LEGACY_CHECKPOINTS,
        runs_root: Path = RUNS_ROOT,
        ) -> Path | None:
    if not legacy_dir.is_dir() or not any(legacy_dir.iterdir()):
        return None
    existing = list((runs_root / "_legacy").glob("*/migration.json"))
    if existing:
        return existing[0].parent
    migration = migrate_legacy_checkpoints(legacy_dir, runs_root)
    print(f"[train-safe] preserved legacy checkpoints at {migration}")
    return migration


def run(
        generations: int = 100,
        neat_config_path: str | Path = NEAT_CONFIG_PATH,
        seed: int | None = None,
        state_path: str | Path | None = None,
        *,
        fresh: bool = False,
        run_id: str | None = None,
        runs_root: str | Path = RUNS_ROOT,
        ) -> Path:
    """Create or resume an isolated run and supervise disposable workers."""
    if (
        os.name == "nt"
        and sys.version_info[:2] == (3, 12)
        and sys.version_info.micro < 7
    ):
        raise RuntimeError(
            "Windows training requires Python 3.12.7 or newer because older "
            "3.12 patch releases repeatedly produced native memory faults"
        )
    if generations < 1:
        raise ValueError("generations must be at least 1")
    config_path = Path(neat_config_path).resolve()
    expected_config_hash = sha256_file(config_path)
    neat_version = _neat_version()
    root_container = Path(runs_root).resolve()

    if fresh:
        _ensure_legacy_preserved(runs_root=root_container)
    paths = resolve_run_paths(
        runs_root=root_container,
        fresh=fresh,
        run_id=run_id,
        state_path=state_path,
    )
    with TrainingLock(paths.lock_path):
        if fresh:
            actual_seed = (
                seed if seed is not None
                else random.SystemRandom().randrange(2**63)
            )
            _initialize_state(
                paths,
                neat_config_path=config_path,
                seed=actual_seed,
            )
            if paths.root.parent == root_container:
                mark_latest(paths, root_container)
        else:
            decision = _validate_resume(
                paths.state_path,
                generations=generations,
                seed=seed,
                expected_config_sha256=expected_config_hash,
                expected_neat_version=neat_version,
            )
            actual_seed = decision.seed
            if decision.complete:
                print(
                    f"[train-safe] run={paths.root.name} already complete: "
                    f"{decision.next_generation}/{generations}; no files changed"
                )
                return paths.root
            print(
                f"[train-safe] resume run={paths.root.name} "
                f"from gen{decision.next_generation} seed={actual_seed}"
            )
        _run_worker_loop(
            state_path=paths.state_path,
            generations=generations,
        )
    print(
        f"[train-safe] completed run={paths.root.name} generations={generations}; "
        f"final is gen{generations - 1}"
    )
    return paths.root


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        suppress_windows_crash_dialogs()
        run_one_generation(sys.argv[2])
    else:
        raise SystemExit("worker entry point requires --worker STATE_PATH")
