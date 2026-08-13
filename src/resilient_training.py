"""Crash-resilient NEAT training with isolated, transactional runs."""
from __future__ import annotations

import copy
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version as package_version
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from typing import Callable
import uuid

import neat

from config.game_config import (
    GLOBAL_RNG,
    HALL_OF_FAME_SIZE,
    HALL_OF_FAME_STORAGE_POLICY,
    NAVIGATION_SEED_GENOMES,
    NEAT_CONFIG_PATH,
    NUM_MAZES,
)
from src.checkpoint_io import (
    CheckpointCompatibilityError,
    MANIFEST_VERSION,
    commit_snapshot,
    fsync_directory,
    load_committed_state,
    sha256_file,
)
from src.behavior_config import behavior_config_sha256
from src.evaluation_suites import make_training_suite
from src.neat_evaluator import SelfPlayEvaluator
from src.navigation_seed import (
    NAVIGATION_INITIALIZER_VERSION,
    seed_navigation_population,
)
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
from src.maze import MAZE_VERSION
from src.neat_network import AllocationLightFeedForwardNetwork
from src.windows_error_mode import suppress_windows_crash_dialogs


STATE_VERSION = 9
SENSOR_VERSION = CURRENT_SENSOR_VERSION
MAX_GENERATION_RETRIES = 8
GENERATION_TIMEOUT_SECONDS = 300
GENERATION_RETRY_TIMEOUT_SECONDS = 600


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


@dataclass(frozen=True)
class WorkerProcessEvidence:
    returncode: int
    stdout: str
    stderr: str
    pid: int


@dataclass(frozen=True)
class WorkerAttemptFiles:
    directory: Path
    stdout_path: Path
    stderr_path: Path


if os.name == "nt":
    class _IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]


    class _JobObjectBasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]


    class _JobObjectExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _JobObjectBasicLimitInformation),
            ("IoInfo", _IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]


class _WindowsKillOnCloseJob:
    """Own a Windows process tree and terminate it when this handle closes."""

    def __init__(self, process) -> None:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = [
            wintypes.HANDLE,
            wintypes.HANDLE,
        ]
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        self._kernel32 = kernel32
        self._handle = handle
        try:
            information = _JobObjectExtendedLimitInformation()
            information.BasicLimitInformation.LimitFlags = 0x00002000
            if not kernel32.SetInformationJobObject(
                    handle,
                    9,
                    ctypes.byref(information),
                    ctypes.sizeof(information),
                    ):
                raise ctypes.WinError(ctypes.get_last_error())
            if not kernel32.AssignProcessToJobObject(
                    handle,
                    wintypes.HANDLE(int(process._handle)),
                    ):
                raise ctypes.WinError(ctypes.get_last_error())
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        if self._handle is None:
            return
        handle = self._handle
        self._handle = None
        self._kernel32.CloseHandle(handle)


def _create_process_tree_owner(process):
    if os.name != "nt" or not hasattr(process, "_handle"):
        return None
    return _WindowsKillOnCloseJob(process)


def _terminate_process_tree(process, owner) -> tuple[object, object]:
    if owner is not None:
        owner.close()
    elif os.name != "nt":
        import signal

        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        if not hasattr(process, "_handle"):
            process.kill()
        else:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True,
                    check=False,
                    timeout=5,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
            if process.poll() is None:
                process.kill()
    try:
        return process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        return process.communicate(timeout=5)


def _process_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        handle = kernel32.OpenProcess(0x00100000, False, pid)
        if not handle:
            return ctypes.get_last_error() == 5
        try:
            return kernel32.WaitForSingleObject(handle, 0) == 0x00000102
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _wait_for_worker_launch_gate() -> bool:
    gate_text = os.environ.get("TRAIN_SAFE_LAUNCH_GATE")
    supervisor_text = os.environ.get("TRAIN_SAFE_SUPERVISOR_PID")
    if not gate_text or not supervisor_text:
        return False
    try:
        supervisor_pid = int(supervisor_text)
    except ValueError:
        return False
    gate_path = Path(gate_text)
    while not gate_path.is_file():
        if not _process_is_alive(supervisor_pid):
            return False
        time.sleep(0.02)
    try:
        return gate_path.read_text("utf-8").strip() == "ready"
    except (OSError, UnicodeError):
        return False


def _launch_process_with_evidence(
        command: list[str],
        *,
        cwd: str,
        env: dict[str, str],
        timeout: int,
        check: bool = False,
        stdout_path: str | Path | None = None,
        stderr_path: str | Path | None = None,
        on_spawned: Callable[[int], None] | None = None,
        on_started: Callable[[int], None] | None = None,
        launch_gate_path: str | Path | None = None,
        ) -> WorkerProcessEvidence:
    del check
    stdout_destination = Path(stdout_path) if stdout_path is not None else None
    stderr_destination = Path(stderr_path) if stderr_path is not None else None
    stdout_handle = None
    stderr_handle = None
    process = None
    stdout_created = False
    stderr_created = False
    try:
        stdout_handle = (
            stdout_destination.open("xb")
            if stdout_destination is not None
            else None
        )
        stdout_created = stdout_handle is not None
        stderr_handle = (
            stderr_destination.open("xb")
            if stderr_destination is not None
            else None
        )
        stderr_created = stderr_handle is not None
        popen_options = {}
        if os.name != "nt":
            popen_options["start_new_session"] = True
        process = subprocess.Popen(
            command,
            cwd=cwd,
            env=env,
            stdout=stdout_handle or subprocess.PIPE,
            stderr=stderr_handle or subprocess.PIPE,
            text=stdout_handle is None and stderr_handle is None,
            encoding=(
                "utf-8" if stdout_handle is None and stderr_handle is None else None
            ),
            errors=(
                "replace" if stdout_handle is None and stderr_handle is None else None
            ),
            **popen_options,
        )
        owner = None
        try:
            if on_spawned is not None:
                on_spawned(process.pid)
            owner = _create_process_tree_owner(process)
        except BaseException:
            if launch_gate_path is not None and not Path(launch_gate_path).exists():
                try:
                    _atomic_create_bytes(b"abort\n", Path(launch_gate_path))
                except BaseException:
                    pass
            try:
                _terminate_process_tree(process, None)
            except BaseException:
                pass
            raise
        timed_out = False
        try:
            if on_started is not None:
                on_started(process.pid)
            if launch_gate_path is not None:
                _atomic_create_bytes(b"ready\n", Path(launch_gate_path))
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                stdout, stderr = _terminate_process_tree(process, owner)
                owner = None
        except BaseException:
            if launch_gate_path is not None and not Path(launch_gate_path).exists():
                try:
                    _atomic_create_bytes(b"abort\n", Path(launch_gate_path))
                except BaseException:
                    pass
            try:
                _terminate_process_tree(process, owner)
            except BaseException:
                pass
            owner = None
            raise
        finally:
            if owner is not None:
                owner.close()
    finally:
        active_error = sys.exception()
        cleanup_errors = []
        for handle in (stdout_handle, stderr_handle):
            if handle is None:
                continue
            try:
                handle.flush()
                os.fsync(handle.fileno())
            except BaseException as error:
                cleanup_errors.append(error)
            finally:
                try:
                    handle.close()
                except BaseException as error:
                    cleanup_errors.append(error)
        if process is None:
            for destination, created in (
                    (stdout_destination, stdout_created),
                    (stderr_destination, stderr_created),
                    ):
                if destination is None or not created:
                    continue
                try:
                    destination.unlink()
                except FileNotFoundError:
                    pass
                except BaseException as error:
                    cleanup_errors.append(error)
        if cleanup_errors:
            if active_error is None:
                raise cleanup_errors[0]
            for error in cleanup_errors:
                active_error.add_note(
                    "worker evidence cleanup also failed: "
                    f"{type(error).__name__}: {error}"
                )
    if stdout_destination is not None:
        stdout = stdout_destination.read_text("utf-8", errors="replace")
    if stderr_destination is not None:
        stderr = stderr_destination.read_text("utf-8", errors="replace")
    stdout = _worker_output_text(stdout)
    stderr = _worker_output_text(stderr)
    if timed_out:
        error = subprocess.TimeoutExpired(
            command,
            timeout,
            output=stdout,
            stderr=stderr,
        )
        error.pid = process.pid
        raise error
    return WorkerProcessEvidence(
        returncode=process.returncode,
        stdout=stdout,
        stderr=stderr,
        pid=process.pid,
    )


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
        "maze_version": state["maze_version"],
        "behavior_config_sha256": state["behavior_config_sha256"],
    }


def _behavior_hash() -> str:
    return behavior_config_sha256(
        state_version=STATE_VERSION,
        manifest_version=MANIFEST_VERSION,
    )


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
        expected_maze_version=MAZE_VERSION,
        expected_behavior_config_sha256=_behavior_hash(),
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
    chaser_seed_ids = seed_navigation_population(
        chaser_pop, cfg, count=NAVIGATION_SEED_GENOMES, role="chaser",
    )
    runner_seed_ids = seed_navigation_population(
        runner_pop, cfg, count=NAVIGATION_SEED_GENOMES, role="runner",
    )
    state = {
        "version": STATE_VERSION,
        "run_id": paths.root.name,
        "seed": seed,
        "neat_version": _neat_version(),
        "neat_config_path": str(config_path),
        "config_sha256": sha256_file(config_path),
        "sensor_version": SENSOR_VERSION,
        "maze_version": MAZE_VERSION,
        "behavior_config_sha256": _behavior_hash(),
        "navigation_initializer_version": NAVIGATION_INITIALIZER_VERSION,
        "navigation_seed_genomes": NAVIGATION_SEED_GENOMES,
        "navigation_anchors": {
            "chaser": copy.deepcopy(
                chaser_pop.population[chaser_seed_ids[0]],
            ),
            "runner": copy.deepcopy(
                runner_pop.population[runner_seed_ids[0]],
            ),
        },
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


def _evaluated_champion(genomes, *, eligible_ids: set[int] | None = None):
    evaluated = [genome for genome in genomes if genome.fitness is not None]
    if not evaluated:
        raise ValueError("cannot save a champion without evaluated genomes")
    eligible = (
        [genome for genome in evaluated if id(genome) in eligible_ids]
        if eligible_ids
        else []
    )
    return max(eligible or evaluated, key=lambda genome: genome.fitness)


def _route_runner_champion(
        genomes,
        metrics: dict,
        *,
        eligible_ids: set[int],
        expected_games: int,
        ):
    """Return the clean, completely evaluated route specialist, if any."""
    if expected_games <= 0:
        return None
    candidates = []
    for genome in genomes:
        genome_id = id(genome)
        route = metrics.get(genome_id)
        fitness = genome.fitness
        if (
                genome_id not in eligible_ids
                or route is None
                or route.games != expected_games
                or fitness is None
                or not math.isfinite(float(fitness))
                ):
            continue
        candidates.append(genome)
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda genome: (
            metrics[id(genome)].survival_rate,
            metrics[id(genome)].normalized_score,
            genome.fitness,
            -int(genome.key),
        ),
    )


def _self_runner_champion(genomes, metrics: dict, *, eligible_ids: set[int]):
    """Return the clean, completely evaluated adversarial survivor, if any."""
    candidates = []
    for genome in genomes:
        genome_id = id(genome)
        adversarial = metrics.get(genome_id)
        if (
                genome_id not in eligible_ids
                or adversarial is None
                or adversarial.current_expected_games <= 0
                or adversarial.expected_games <= 0
                or adversarial.current_games
                != adversarial.current_expected_games
                or adversarial.hall_of_fame_games
                != adversarial.hall_of_fame_expected_games
                or not 0 <= adversarial.current_survivals
                <= adversarial.current_games
                or not 0 <= adversarial.hall_of_fame_survivals
                <= adversarial.hall_of_fame_games
                or not math.isfinite(
                    float(adversarial.current_normalized_score)
                )
                or not 0.0
                <= float(adversarial.current_normalized_score) <= 1.0
                or not math.isfinite(
                    float(adversarial.hall_of_fame_normalized_score)
                )
                or not 0.0
                <= float(adversarial.hall_of_fame_normalized_score) <= 1.0
                or genome.fitness is None
                or not math.isfinite(float(genome.fitness))
                ):
            continue
        candidates.append(genome)
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda genome: (
            metrics[id(genome)].survival_rate,
            metrics[id(genome)].hall_of_fame_survival_rate,
            metrics[id(genome)].normalized_score,
            genome.fitness,
            -int(genome.key),
        ),
    )


def _balanced_route_runner_champion(
        genomes,
        metrics: dict,
        *,
        eligible_ids: set[int],
        expected_games: int,
        ):
    """Return a clean 1-of-3 route survivor with the best total fitness."""
    if expected_games != 3:
        return None
    candidates = []
    for genome in genomes:
        genome_id = id(genome)
        route = metrics.get(genome_id)
        fitness = genome.fitness
        if (
                genome_id not in eligible_ids
                or route is None
                or route.games != expected_games
                or route.survivals != 1
                or fitness is None
                or not math.isfinite(float(fitness))
                or not math.isfinite(float(route.normalized_score))
                or not 0.0 <= float(route.normalized_score) <= 1.0
                ):
            continue
        candidates.append(genome)
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda genome: (
            float(genome.fitness),
            metrics[id(genome)].normalized_score,
            -int(genome.key),
        ),
    )


def _reinject_navigation_anchor(population, cfg, anchor) -> int:
    """Keep one clean neural baseline evaluated in every generation."""
    target_id = max(population.population)
    injected = copy.deepcopy(anchor)
    injected.key = target_id
    injected.fitness = None
    population.population[target_id] = injected
    population.species.speciate(
        cfg, population.population, population.generation,
    )
    return target_id


def _genome_behavior_fingerprint(genome, config) -> str:
    """Return a stable identity for network behavior, excluding record metadata."""
    network = AllocationLightFeedForwardNetwork.create(genome, config)
    payload = {
        "inputs": network.input_nodes,
        "outputs": network.output_nodes,
        "node_evals": [
            {
                "key": node_key,
                "activation": genome.nodes[node_key].activation,
                "bias": bias,
                "response": response,
                "links": links,
            }
            for node_key, _activation, bias, response, links
            in network.node_evals
        ],
    }
    serialized = json.dumps(
        payload,
        allow_nan=False,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("ascii")
    return hashlib.sha256(serialized).hexdigest()


def _deduplicated_hall_of_fame(
        entries, generation: int, genome, *, config,
        ) -> list:
    """Keep the most recent record for each behaviorally distinct genome."""
    compacted = []
    for entry in [*entries, (generation, genome)]:
        fingerprint = _genome_behavior_fingerprint(entry[1], config)
        compacted = [
            existing
            for existing in compacted
            if existing[0] != fingerprint
        ]
        compacted.append((fingerprint, entry))
    return [
        entry for _fingerprint, entry in compacted[-HALL_OF_FAME_SIZE:]
    ]


def _updated_hall_of_fame(
        state: dict, generation: int, chaser, runner, *, config,
        ) -> dict:
    if HALL_OF_FAME_STORAGE_POLICY != (
            "fitness-neutral-allocation-light-phenotype-v1"
            ):
        raise RuntimeError(
            "unsupported Hall of Fame storage policy: "
            f"{HALL_OF_FAME_STORAGE_POLICY}"
        )
    existing = state.get("hall_of_fame", {"chaser": [], "runner": []})
    return {
        "chaser": _deduplicated_hall_of_fame(
            existing.get("chaser", []), generation, chaser, config=config,
        ),
        "runner": _deduplicated_hall_of_fame(
            existing.get("runner", []), generation, runner, config=config,
        ),
    }


def run_one_generation(path: str | Path) -> None:
    """Worker entry point: evaluate and atomically commit exactly one generation."""
    state_path = Path(path).resolve()
    state, manifest = _load_state(
        state_path,
        expected_state_version=STATE_VERSION,
        expected_sensor_version=SENSOR_VERSION,
        expected_maze_version=MAZE_VERSION,
        expected_behavior_config_sha256=_behavior_hash(),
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
        generation=generation,
    )
    chasers = list(chaser_pop.population.values())
    runners = list(runner_pop.population.values())
    evaluator.evaluate_generation(chasers, runners)
    chaser_champion = _evaluated_champion(
        chasers,
        eligible_ids=evaluator.last_navigation_eligible["chaser"],
    )
    runner_champion = _evaluated_champion(
        runners,
        eligible_ids=evaluator.last_navigation_eligible["runner"],
    )
    runner_self_champion = _self_runner_champion(
        runners,
        evaluator.last_runner_adversarial_metrics,
        eligible_ids=evaluator.last_navigation_eligible["runner"],
    )
    runner_route_champion = _route_runner_champion(
        runners,
        evaluator.last_runner_route_greedy_metrics,
        eligible_ids=evaluator.last_navigation_eligible["runner"],
        expected_games=evaluator.last_runner_route_greedy_expected_games,
    )
    runner_balanced_route_champion = _balanced_route_runner_champion(
        runners,
        evaluator.last_runner_route_greedy_metrics,
        eligible_ids=evaluator.last_navigation_eligible["runner"],
        expected_games=evaluator.last_runner_route_greedy_expected_games,
    )
    print(
        f"[Gen {generation}] chaser={chaser_champion.fitness:.1f} "
        f"runner={runner_champion.fitness:.1f}"
    )

    _next_generation(chaser_pop, cfg)
    _next_generation(runner_pop, cfg)
    anchors = state["navigation_anchors"]
    _reinject_navigation_anchor(chaser_pop, cfg, anchors["chaser"])
    _reinject_navigation_anchor(runner_pop, cfg, anchors["runner"])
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
            state,
            generation,
            chaser_champion,
            runner_champion,
            config=cfg,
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
        runner_self_champion=runner_self_champion,
        runner_route_champion=runner_route_champion,
        runner_balanced_route_champion=runner_balanced_route_champion,
    )


def _recorded_worker_retry_budget(
        run_root: Path,
        generation: int,
        ) -> tuple[int, int]:
    """Return persisted launched/timeout attempts for an uncommitted generation."""
    attempt_root = (
        run_root / "metadata" / "training-attempts" / f"gen{generation:06d}"
    )
    attempts = 0
    timeouts = 0
    if not attempt_root.is_dir():
        return attempts, timeouts
    for directory in attempt_root.iterdir():
        if not directory.is_dir() or not directory.name.startswith("attempt-"):
            continue
        record_path = directory / "attempt.json"
        spawn_path = directory / "attempt-spawn.json"
        launch_path = directory / "attempt-launch.json"
        if record_path.is_file():
            try:
                payload = json.loads(record_path.read_text("utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                attempts += 1
                continue
            status = payload.get("process_status")
            if (
                    status == "launch_error"
                    and not spawn_path.is_file()
                    and not launch_path.is_file()
                    ):
                continue
            if payload.get("commit_verified") is True:
                continue
            attempts += 1
            if payload.get("timed_out") is True:
                timeouts += 1
        elif spawn_path.is_file() or launch_path.is_file():
            attempts += 1
    return attempts, timeouts


def _abnormal_attempt_commit_verified(
        state_path: Path,
        generation: int,
        manifest_sha256_before: str | None,
        ) -> bool:
    manifest_path = state_path.parent / "manifest.json"
    manifest_sha256_after = (
        sha256_file(manifest_path) if manifest_path.is_file() else None
    )
    if manifest_sha256_after == manifest_sha256_before:
        return False
    committed, _manifest = _load_state(state_path)
    next_generation = committed["next_generation"]
    if next_generation == generation + 1:
        return True
    if next_generation == generation:
        return False
    raise RuntimeError(
        f"worker changed manifest from gen{generation} to unexpected "
        f"next_generation={next_generation}"
    )


def _run_worker_loop(
        *,
        state_path: str | Path,
        generations: int,
        launch: Callable | None = None,
        ) -> None:
    retries = 0
    timeout_retries = 0
    active_generation = None
    supervisor_attempts = 0
    state_path = Path(state_path).resolve()
    launcher = launch or _launch_process_with_evidence
    while True:
        state, _manifest = _load_state(state_path)
        generation = state["next_generation"]
        if generation >= generations:
            return
        if generation != active_generation:
            retries, timeout_retries = _recorded_worker_retry_budget(
                state_path.parent,
                generation,
            )
            active_generation = generation
            supervisor_attempts = 0
            if retries >= MAX_GENERATION_RETRIES:
                raise RuntimeError(
                    f"gen{generation} retry budget already exhausted: "
                    f"{retries}/{MAX_GENERATION_RETRIES} recorded worker attempts"
                )
        environment = os.environ.copy()
        environment["PYTHONFAULTHANDLER"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8:backslashreplace"
        timeout_seconds = (
            GENERATION_RETRY_TIMEOUT_SECONDS
            if timeout_retries
            else GENERATION_TIMEOUT_SECONDS
        )
        attempt_sequence = _next_worker_attempt_sequence(
            state_path.parent,
            generation,
        )
        supervisor_attempts += 1
        supervisor_attempt = supervisor_attempts
        manifest_path = state_path.parent / "manifest.json"
        manifest_sha256_before = (
            sha256_file(manifest_path) if manifest_path.is_file() else None
        )
        started_at_utc = datetime.now(timezone.utc).isoformat()
        started_monotonic = time.monotonic()
        command = [
            sys.executable,
            "-u",
            "-m",
            "src.resilient_training",
            "--worker",
            str(state_path),
        ]
        attempt_files = _begin_worker_attempt(
            run_root=state_path.parent,
            generation=generation,
            attempt_sequence=attempt_sequence,
            supervisor_attempt=supervisor_attempt,
            timeout_seconds=timeout_seconds,
            started_at_utc=started_at_utc,
            manifest_sha256_before=manifest_sha256_before,
            command=command,
        )
        launch_gate_path = attempt_files.directory / "launch-ready"
        environment["TRAIN_SAFE_LAUNCH_GATE"] = str(launch_gate_path)
        environment["TRAIN_SAFE_SUPERVISOR_PID"] = str(os.getpid())

        launcher_pid = None

        def record_spawn(pid: int) -> None:
            nonlocal launcher_pid
            launcher_pid = pid
            _record_worker_spawn(
                attempt_files=attempt_files,
                pid=pid,
                generation=generation,
                attempt_sequence=attempt_sequence,
                supervisor_attempt=supervisor_attempt,
            )

        def record_launch(pid: int) -> None:
            _record_worker_launch(
                attempt_files=attempt_files,
                pid=pid,
                generation=generation,
                attempt_sequence=attempt_sequence,
                supervisor_attempt=supervisor_attempt,
            )

        try:
            completed = launcher(
                command,
                cwd=str(PROJECT_ROOT),
                env=environment,
                check=False,
                timeout=timeout_seconds,
                stdout_path=attempt_files.stdout_path,
                stderr_path=attempt_files.stderr_path,
                on_spawned=record_spawn,
                on_started=record_launch,
                launch_gate_path=launch_gate_path,
            )
        except subprocess.TimeoutExpired as error:
            try:
                commit_verified = _abnormal_attempt_commit_verified(
                    state_path,
                    generation,
                    manifest_sha256_before,
                )
            except BaseException as verification_error:
                try:
                    _record_worker_attempt(
                        attempt_files=attempt_files,
                        generation=generation,
                        attempt_sequence=attempt_sequence,
                        supervisor_attempt=supervisor_attempt,
                        pid=getattr(error, "pid", None),
                        timeout_seconds=timeout_seconds,
                        timed_out=True,
                        returncode=None,
                        stdout=getattr(error, "stdout", None),
                        stderr=getattr(error, "stderr", None),
                        started_at_utc=started_at_utc,
                        duration_seconds=time.monotonic() - started_monotonic,
                        manifest_sha256_before=manifest_sha256_before,
                        manifest_path=manifest_path,
                        process_status="timed_out",
                        commit_verified=False,
                        supervisor_error=verification_error,
                    )
                except BaseException as evidence_error:
                    verification_error.add_note(
                        "worker attempt evidence finalization also failed: "
                        f"{type(evidence_error).__name__}: {evidence_error}"
                    )
                raise verification_error from error
            _record_worker_attempt(
                attempt_files=attempt_files,
                generation=generation,
                attempt_sequence=attempt_sequence,
                supervisor_attempt=supervisor_attempt,
                pid=getattr(error, "pid", None),
                timeout_seconds=timeout_seconds,
                timed_out=True,
                returncode=None,
                stdout=getattr(error, "stdout", None),
                stderr=getattr(error, "stderr", None),
                started_at_utc=started_at_utc,
                duration_seconds=time.monotonic() - started_monotonic,
                manifest_sha256_before=manifest_sha256_before,
                manifest_path=manifest_path,
                process_status="timed_out",
                commit_verified=commit_verified,
            )
            _emit_worker_output(
                getattr(error, "stdout", None),
                getattr(error, "stderr", None),
            )
            if commit_verified:
                print(
                    f"[train-safe] gen{generation} worker timed out after "
                    "committing a verified checkpoint"
                )
                active_generation = None
                continue
            retries += 1
            timeout_retries += 1
            print(
                f"[train-safe] gen{generation} worker exceeded "
                f"{timeout_seconds}s; retry "
                f"{retries}/{MAX_GENERATION_RETRIES}"
            )
            if retries >= MAX_GENERATION_RETRIES:
                raise RuntimeError(
                    f"gen{generation} timed out "
                    f"{MAX_GENERATION_RETRIES} consecutive times"
                )
            continue
        except BaseException as error:
            if launcher_pid is None:
                process_status = "launch_error"
            elif (attempt_files.directory / "attempt-launch.json").is_file():
                process_status = "capture_error"
            else:
                process_status = "containment_error"
            verification_error = None
            try:
                commit_verified = _abnormal_attempt_commit_verified(
                    state_path,
                    generation,
                    manifest_sha256_before,
                )
            except BaseException as caught:
                commit_verified = False
                verification_error = caught
            evidence_error = None
            try:
                _record_worker_attempt(
                    attempt_files=attempt_files,
                    generation=generation,
                    attempt_sequence=attempt_sequence,
                    supervisor_attempt=supervisor_attempt,
                    pid=launcher_pid or getattr(error, "pid", None),
                    timeout_seconds=timeout_seconds,
                    timed_out=False,
                    returncode=None,
                    stdout=getattr(error, "stdout", None),
                    stderr=getattr(error, "stderr", None),
                    started_at_utc=started_at_utc,
                    duration_seconds=time.monotonic() - started_monotonic,
                    manifest_sha256_before=manifest_sha256_before,
                    manifest_path=manifest_path,
                    process_status=process_status,
                    commit_verified=commit_verified,
                    supervisor_error=verification_error or error,
                )
            except BaseException as caught:
                evidence_error = caught
                error.add_note(
                    "worker attempt evidence finalization also failed: "
                    f"{type(caught).__name__}: {caught}"
                )
            if verification_error is not None:
                raise verification_error from error
            if evidence_error is not None:
                raise evidence_error from error
            if commit_verified:
                print(
                    f"[train-safe] gen{generation} supervisor capture failed "
                    "after a verified checkpoint commit"
                )
                active_generation = None
                continue
            raise
        _emit_worker_output(
            getattr(completed, "stdout", None),
            getattr(completed, "stderr", None),
        )
        if completed.returncode != 0:
            try:
                commit_verified = _abnormal_attempt_commit_verified(
                    state_path,
                    generation,
                    manifest_sha256_before,
                )
            except BaseException as verification_error:
                try:
                    _record_worker_attempt(
                        attempt_files=attempt_files,
                        generation=generation,
                        attempt_sequence=attempt_sequence,
                        supervisor_attempt=supervisor_attempt,
                        pid=getattr(completed, "pid", None),
                        timeout_seconds=timeout_seconds,
                        timed_out=False,
                        returncode=completed.returncode,
                        stdout=getattr(completed, "stdout", None),
                        stderr=getattr(completed, "stderr", None),
                        started_at_utc=started_at_utc,
                        duration_seconds=time.monotonic() - started_monotonic,
                        manifest_sha256_before=manifest_sha256_before,
                        manifest_path=manifest_path,
                        process_status="failed",
                        commit_verified=False,
                        supervisor_error=verification_error,
                    )
                except BaseException as evidence_error:
                    verification_error.add_note(
                        "worker attempt evidence finalization also failed: "
                        f"{type(evidence_error).__name__}: {evidence_error}"
                    )
                raise verification_error
            _record_worker_attempt(
                attempt_files=attempt_files,
                generation=generation,
                attempt_sequence=attempt_sequence,
                supervisor_attempt=supervisor_attempt,
                pid=getattr(completed, "pid", None),
                timeout_seconds=timeout_seconds,
                timed_out=False,
                returncode=completed.returncode,
                stdout=getattr(completed, "stdout", None),
                stderr=getattr(completed, "stderr", None),
                started_at_utc=started_at_utc,
                duration_seconds=time.monotonic() - started_monotonic,
                manifest_sha256_before=manifest_sha256_before,
                manifest_path=manifest_path,
                process_status="failed",
                commit_verified=commit_verified,
            )
            if commit_verified:
                print(
                    f"[train-safe] gen{generation} worker exited "
                    f"{completed.returncode} after committing a verified checkpoint"
                )
                active_generation = None
                continue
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
        try:
            committed, _manifest = _load_state(state_path)
        except BaseException as error:
            try:
                _record_worker_attempt(
                    attempt_files=attempt_files,
                    generation=generation,
                    attempt_sequence=attempt_sequence,
                    supervisor_attempt=supervisor_attempt,
                    pid=getattr(completed, "pid", None),
                    timeout_seconds=timeout_seconds,
                    timed_out=False,
                    returncode=completed.returncode,
                    stdout=getattr(completed, "stdout", None),
                    stderr=getattr(completed, "stderr", None),
                    started_at_utc=started_at_utc,
                    duration_seconds=time.monotonic() - started_monotonic,
                    manifest_sha256_before=manifest_sha256_before,
                    manifest_path=manifest_path,
                    process_status="unverified",
                    commit_verified=False,
                    supervisor_error=error,
                )
            except BaseException as evidence_error:
                error.add_note(
                    "worker attempt evidence finalization also failed: "
                    f"{type(evidence_error).__name__}: {evidence_error}"
                )
            raise
        if committed["next_generation"] != generation + 1:
            _record_worker_attempt(
                attempt_files=attempt_files,
                generation=generation,
                attempt_sequence=attempt_sequence,
                supervisor_attempt=supervisor_attempt,
                pid=getattr(completed, "pid", None),
                timeout_seconds=timeout_seconds,
                timed_out=False,
                returncode=completed.returncode,
                stdout=getattr(completed, "stdout", None),
                stderr=getattr(completed, "stderr", None),
                started_at_utc=started_at_utc,
                duration_seconds=time.monotonic() - started_monotonic,
                manifest_sha256_before=manifest_sha256_before,
                manifest_path=manifest_path,
                process_status="unverified",
                commit_verified=False,
            )
            raise RuntimeError("worker did not commit the expected next generation")
        _record_worker_attempt(
            attempt_files=attempt_files,
            generation=generation,
            attempt_sequence=attempt_sequence,
            supervisor_attempt=supervisor_attempt,
            pid=getattr(completed, "pid", None),
            timeout_seconds=timeout_seconds,
            timed_out=False,
            returncode=completed.returncode,
            stdout=getattr(completed, "stdout", None),
            stderr=getattr(completed, "stderr", None),
            started_at_utc=started_at_utc,
            duration_seconds=time.monotonic() - started_monotonic,
            manifest_sha256_before=manifest_sha256_before,
            manifest_path=manifest_path,
            process_status="succeeded",
            commit_verified=True,
        )
        retries = 0
        timeout_retries = 0
        if committed["next_generation"] >= generations:
            return


def _next_worker_attempt_sequence(run_root: Path, generation: int) -> int:
    attempt_root = (
        run_root / "metadata" / "training-attempts" / f"gen{generation:06d}"
    )
    highest = 0
    if attempt_root.is_dir():
        for path in attempt_root.iterdir():
            if not path.is_dir() or not path.name.startswith("attempt-"):
                continue
            try:
                highest = max(highest, int(path.name.split("-", 2)[1]))
            except (IndexError, ValueError):
                continue
    return highest + 1


def _worker_output_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace").replace("\r\n", "\n")
    return str(value)


def _atomic_create_bytes(data: bytes, path: Path) -> None:
    """Create a complete immutable evidence file without replacing a peer."""
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        with temporary.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
        fsync_directory(path.parent)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def _begin_worker_attempt(
        *,
        run_root: Path,
        generation: int,
        attempt_sequence: int,
        supervisor_attempt: int,
        timeout_seconds: int,
        started_at_utc: str,
        manifest_sha256_before: str | None,
        command: list[str],
        ) -> WorkerAttemptFiles:
    attempt_root = (
        run_root / "metadata" / "training-attempts" / f"gen{generation:06d}"
    )
    attempt_root.mkdir(parents=True, exist_ok=True)
    attempt_id = f"attempt-{attempt_sequence:06d}-{uuid.uuid4().hex[:12]}"
    directory = attempt_root / attempt_id
    directory.mkdir()
    start_payload = {
        "schema_version": 1,
        "status": "running",
        "generation": generation,
        "attempt_sequence": attempt_sequence,
        "supervisor_attempt": supervisor_attempt,
        "timeout_seconds": timeout_seconds,
        "started_at_utc": started_at_utc,
        "manifest_sha256_before": manifest_sha256_before,
        "command": command,
    }
    _atomic_create_bytes(
        (
            json.dumps(
                start_payload,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        ).encode("utf-8"),
        directory / "attempt-start.json",
    )
    fsync_directory(attempt_root)
    return WorkerAttemptFiles(
        directory=directory,
        stdout_path=directory / "stdout.log",
        stderr_path=directory / "stderr.log",
    )


def _reported_worker_pid(stdout_text: str) -> int | None:
    prefix = "[train-safe-worker] pid="
    for line in stdout_text.splitlines():
        if not line.startswith(prefix):
            continue
        try:
            pid = int(line.removeprefix(prefix))
        except ValueError:
            return None
        return pid if pid > 0 else None
    return None


def _record_worker_launch(
        *,
        attempt_files: WorkerAttemptFiles,
        pid: int,
        generation: int,
        attempt_sequence: int,
        supervisor_attempt: int,
        ) -> Path:
    payload = {
        "schema_version": 1,
        "generation": generation,
        "attempt_sequence": attempt_sequence,
        "supervisor_attempt": supervisor_attempt,
        "launcher_pid": pid,
        "launched_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    path = attempt_files.directory / "attempt-launch.json"
    _atomic_create_bytes(
        (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        .encode("utf-8"),
        path,
    )
    return path


def _record_worker_spawn(
        *,
        attempt_files: WorkerAttemptFiles,
        pid: int,
        generation: int,
        attempt_sequence: int,
        supervisor_attempt: int,
        ) -> Path:
    payload = {
        "schema_version": 1,
        "generation": generation,
        "attempt_sequence": attempt_sequence,
        "supervisor_attempt": supervisor_attempt,
        "launcher_pid": pid,
        "containment_ready": False,
        "spawned_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    path = attempt_files.directory / "attempt-spawn.json"
    _atomic_create_bytes(
        (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        .encode("utf-8"),
        path,
    )
    return path


def _emit_worker_output(stdout, stderr) -> None:
    stdout_text = _worker_output_text(stdout)
    stderr_text = _worker_output_text(stderr)
    if stdout_text:
        print(stdout_text, end="")
    if stderr_text:
        print(stderr_text, end="", file=sys.stderr)


def _record_worker_attempt(
        *,
        attempt_files: WorkerAttemptFiles,
        generation: int,
        attempt_sequence: int,
        supervisor_attempt: int,
        pid: int | None,
        timeout_seconds: int,
        timed_out: bool,
        returncode: int | None,
        stdout,
        stderr,
        started_at_utc: str,
        duration_seconds: float,
        manifest_sha256_before: str | None,
        manifest_path: Path,
        process_status: str,
        commit_verified: bool,
        supervisor_error: BaseException | None = None,
        ) -> Path:
    record_path = attempt_files.directory / "attempt.json"
    if record_path.exists():
        raise FileExistsError(f"worker evidence already finalized: {record_path}")
    stdout_text = _worker_output_text(stdout)
    stderr_text = _worker_output_text(stderr)
    stdout_path = attempt_files.stdout_path
    stderr_path = attempt_files.stderr_path
    if not stdout_path.exists():
        _atomic_create_bytes(stdout_text.encode("utf-8"), stdout_path)
    if not stderr_path.exists():
        _atomic_create_bytes(stderr_text.encode("utf-8"), stderr_path)
    stdout_text = stdout_path.read_text("utf-8", errors="replace")
    stderr_text = stderr_path.read_text("utf-8", errors="replace")
    manifest_sha256_after = (
        sha256_file(manifest_path) if manifest_path.is_file() else None
    )
    payload = {
        "schema_version": 1,
        "generation": generation,
        "attempt_sequence": attempt_sequence,
        "supervisor_attempt": supervisor_attempt,
        "launcher_pid": pid,
        "worker_pid": _reported_worker_pid(stdout_text),
        "started_at_utc": started_at_utc,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": duration_seconds,
        "timeout_seconds": timeout_seconds,
        "timed_out": timed_out,
        "process_status": process_status,
        "commit_verified": commit_verified,
        "containment_ready": (
            attempt_files.directory.joinpath("attempt-launch.json").is_file()
        ),
        "supervisor_error_type": (
            type(supervisor_error).__name__ if supervisor_error is not None else None
        ),
        "supervisor_error_message": (
            str(supervisor_error) if supervisor_error is not None else None
        ),
        "returncode": returncode,
        "returncode_hex": (
            f"0x{returncode & 0xFFFFFFFF:08X}"
            if isinstance(returncode, int)
            else None
        ),
        "manifest_sha256_before": manifest_sha256_before,
        "manifest_sha256_after": manifest_sha256_after,
        "stdout_sha256": sha256_file(stdout_path),
        "stderr_sha256": sha256_file(stderr_path),
    }
    _atomic_create_bytes(
        (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        .encode("utf-8"),
        record_path,
    )
    fsync_directory(attempt_files.directory)
    return attempt_files.directory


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
        print(f"[train-safe-worker] pid={os.getpid()}", flush=True)
        if not _wait_for_worker_launch_gate():
            raise SystemExit("training supervisor exited before worker launch gate")
        run_one_generation(sys.argv[2])
    else:
        raise SystemExit("worker entry point requires --worker STATE_PATH")
