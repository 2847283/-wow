"""Direct tests for safe run creation, resume, locking, and worker recovery."""
from __future__ import annotations

import copy
import ctypes
import json
import pickle
from pathlib import Path
import os
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from src.checkpoint_io import (
    CheckpointCompatibilityError,
    commit_snapshot,
    sha256_file,
)


def _committed_state(
        root: Path,
        *,
        seed: int = 17,
        next_generation: int = 2,
        state_version: int = 9,
        config_hash: str = "cfg",
        sensor_version: str | None = None,
        behavior_hash: str | None = None,
        ) -> Path:
    from src.behavior_config import behavior_config_sha256
    from src.checkpoint_io import MANIFEST_VERSION
    from src.maze import MAZE_VERSION
    from src.sensors import CURRENT_SENSOR_VERSION

    sensor_version = sensor_version or CURRENT_SENSOR_VERSION
    state_path = root / "training_state.pkl"
    metadata = {
        "state_version": state_version,
        "run_id": root.name,
        "seed": seed,
        "neat_version": "2.0.0",
        "config_sha256": config_hash,
        "sensor_version": sensor_version,
    }
    if state_version >= 9:
        metadata.update({
            "maze_version": MAZE_VERSION,
            "behavior_config_sha256": (
                behavior_hash
                or behavior_config_sha256(
                    state_version=9,
                    manifest_version=MANIFEST_VERSION,
                )
            ),
        })
    commit_snapshot(
        run_root=root,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0, "seed": seed},
        mazes=["initial"],
    )
    for generation in range(next_generation):
        commit_snapshot(
            run_root=root,
            state_path=state_path,
            metadata=metadata,
            generation=generation,
            next_generation=generation + 1,
            state={"next_generation": generation + 1, "seed": seed},
            mazes=[f"maze-{generation}"],
            chaser=f"chaser-{generation}",
            runner=f"runner-{generation}",
        )
    return state_path


def test_resume_without_seed_inherits_committed_seed(tmp_path):
    from src.resilient_training import _validate_resume

    state_path = _committed_state(tmp_path / "run")
    decision = _validate_resume(
        state_path,
        generations=5,
        seed=None,
        expected_config_sha256="cfg",
        expected_neat_version="2.0.0",
    )

    assert decision.seed == 17
    assert decision.next_generation == 2
    assert decision.complete is False


def test_completed_target_is_noop(tmp_path):
    from src.resilient_training import _validate_resume

    state_path = _committed_state(tmp_path / "run", next_generation=3)
    decision = _validate_resume(
        state_path,
        generations=3,
        seed=None,
        expected_config_sha256="cfg",
        expected_neat_version="2.0.0",
    )

    assert decision.complete is True
    assert decision.next_generation == 3


def test_completed_run_is_a_full_directory_noop(tmp_path):
    from config.game_config import NEAT_CONFIG_PATH
    from src.resilient_training import run

    run_root = tmp_path / "run"
    state_path = _committed_state(
        run_root,
        next_generation=3,
        config_hash=sha256_file(NEAT_CONFIG_PATH),
    )
    (run_root / ".training.lock").write_bytes(b"0")

    def snapshot():
        return {
            path.relative_to(run_root).as_posix(): sha256_file(path)
            for path in run_root.rglob("*")
            if path.is_file()
        }

    before = snapshot()
    result = run(
        generations=3,
        neat_config_path=NEAT_CONFIG_PATH,
        state_path=state_path,
    )

    assert result == run_root.resolve()
    assert snapshot() == before
    assert not (run_root / "metadata" / "training-attempts").exists()


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"seed": 99}, "seed"),
        ({"expected_config_sha256": "different"}, "config"),
    ],
)
def test_resume_mismatch_is_rejected(tmp_path, override, message):
    from src.resilient_training import _validate_resume

    state_path = _committed_state(tmp_path / "run")
    arguments = {
        "generations": 5,
        "seed": None,
        "expected_config_sha256": "cfg",
        "expected_neat_version": "2.0.0",
    }
    arguments.update(override)
    with pytest.raises(CheckpointCompatibilityError, match=message):
        _validate_resume(state_path, **arguments)


def test_state_version_mismatch_is_rejected(tmp_path):
    from src.resilient_training import _validate_resume

    state_path = _committed_state(tmp_path / "run", state_version=8)
    with pytest.raises(CheckpointCompatibilityError, match="state version"):
        _validate_resume(
            state_path,
            generations=5,
            seed=None,
            expected_config_sha256="cfg",
            expected_neat_version="2.0.0",
        )


def test_state_v9_and_behavior_hash_mismatch_are_enforced(tmp_path):
    from src.resilient_training import STATE_VERSION, _validate_resume

    assert STATE_VERSION == 9
    state_path = _committed_state(
        tmp_path / "run",
        behavior_hash="different-behavior",
    )
    with pytest.raises(CheckpointCompatibilityError, match="behavior config"):
        _validate_resume(
            state_path,
            generations=5,
            seed=None,
            expected_config_sha256="cfg",
            expected_neat_version="2.0.0",
        )


def test_fresh_run_is_unique_and_custom_state_path_isolated(tmp_path):
    from src.run_layout import resolve_run_paths

    runs_root = tmp_path / "runs"
    paths = resolve_run_paths(
        runs_root=runs_root,
        fresh=True,
        run_id="fresh-one",
    )
    assert paths.root == runs_root / "fresh-one"
    assert paths.state_path.parent == paths.root
    assert paths.generations_dir.parent == paths.root
    assert paths.manifest_path.parent == paths.root

    with pytest.raises(FileExistsError, match="already exists"):
        resolve_run_paths(
            runs_root=runs_root,
            fresh=True,
            run_id="fresh-one",
        )

    custom = tmp_path / "custom" / "my-state.pkl"
    custom_paths = resolve_run_paths(
        runs_root=runs_root,
        fresh=True,
        state_path=custom,
    )
    assert custom_paths.root == custom.parent
    assert custom_paths.state_path == custom
    assert custom_paths.generations_dir.parent == custom.parent
    assert custom_paths.metadata_dir.parent == custom.parent


def test_fresh_state_seeds_both_populations_once(tmp_path):
    import neat

    from config.game_config import NEAT_CONFIG_PATH
    from src.checkpoint_io import load_neat_config
    from src.controller import controller_from_genome
    from src.resilient_training import _initialize_state
    from src.run_layout import resolve_run_paths
    from src.sensors import input_size

    paths = resolve_run_paths(
        runs_root=tmp_path / "runs",
        fresh=True,
        run_id="waypoint-seeded",
    )
    state, _manifest = _initialize_state(
        paths,
        neat_config_path=NEAT_CONFIG_PATH,
        seed=2026080128,
    )

    assert state["navigation_initializer_version"] == (
        "mixed-momentum-tactical-prior-v8"
    )
    assert state["navigation_seed_genomes"] == 10
    assert set(state["navigation_anchors"]) == {"chaser", "runner"}
    cfg = load_neat_config()
    observation = [1.0, 0.0, *([0.0] * (input_size() - 2))]
    for role in ("chaser", "runner"):
        population = neat.Population(
            cfg, initial_state=state[f"{role}_population"],
        )
        seeded_ids = tuple(sorted(population.population)[:10])
        assert all(
            controller_from_genome(
                population.population[genome_id], cfg,
            ).act(observation, range(5)) == 4
            for genome_id in seeded_ids
        )


def test_navigation_aware_champion_prefers_clean_then_falls_back():
    from src.resilient_training import _evaluated_champion

    dirty = SimpleNamespace(fitness=20.0)
    clean = SimpleNamespace(fitness=10.0)

    assert _evaluated_champion([dirty, clean], eligible_ids={id(clean)}) is clean
    assert _evaluated_champion([dirty, clean], eligible_ids=set()) is dirty


def test_route_runner_champion_uses_survival_score_fitness_and_cleanliness():
    from src.neat_evaluator import RunnerRouteGreedyMetrics
    from src.resilient_training import _route_runner_champion

    dirty = SimpleNamespace(key=1, fitness=30.0)
    lower_route = SimpleNamespace(key=2, fitness=20.0)
    higher_route = SimpleNamespace(key=3, fitness=10.0)
    metrics = {
        id(dirty): RunnerRouteGreedyMetrics(3, 3, 1.0),
        id(lower_route): RunnerRouteGreedyMetrics(3, 1, 0.6),
        id(higher_route): RunnerRouteGreedyMetrics(3, 2, 0.5),
    }

    assert _route_runner_champion(
        [dirty, lower_route, higher_route],
        metrics=metrics,
        eligible_ids={id(lower_route), id(higher_route)},
        expected_games=3,
    ) is higher_route
    assert _route_runner_champion(
        [dirty, lower_route],
        metrics=metrics,
        eligible_ids=set(),
        expected_games=3,
    ) is None
    assert _route_runner_champion(
        [higher_route],
        metrics={
            id(higher_route): RunnerRouteGreedyMetrics(2, 2, 1.0),
        },
        eligible_ids={id(higher_route)},
        expected_games=3,
    ) is None


def test_route_runner_champion_has_deterministic_tie_breaks():
    from src.neat_evaluator import RunnerRouteGreedyMetrics
    from src.resilient_training import _route_runner_champion

    lower_score = SimpleNamespace(key=1, fitness=99.0)
    lower_fitness = SimpleNamespace(key=2, fitness=8.0)
    higher_key = SimpleNamespace(key=9, fitness=10.0)
    lower_key = SimpleNamespace(key=3, fitness=10.0)
    genomes = [lower_score, lower_fitness, higher_key, lower_key]
    metrics = {
        id(lower_score): RunnerRouteGreedyMetrics(3, 2, 0.4),
        id(lower_fitness): RunnerRouteGreedyMetrics(3, 2, 0.7),
        id(higher_key): RunnerRouteGreedyMetrics(3, 2, 0.7),
        id(lower_key): RunnerRouteGreedyMetrics(3, 2, 0.7),
    }

    assert _route_runner_champion(
        genomes,
        metrics,
        eligible_ids={id(genome) for genome in genomes},
        expected_games=3,
    ) is lower_key


def test_self_runner_champion_requires_clean_complete_adversarial_games():
    from src.neat_evaluator import RunnerAdversarialMetrics
    from src.resilient_training import _self_runner_champion

    dirty = SimpleNamespace(key=1, fitness=100.0)
    incomplete = SimpleNamespace(key=2, fitness=90.0)
    lower_survival = SimpleNamespace(key=3, fitness=80.0)
    higher_survival = SimpleNamespace(key=4, fitness=10.0)

    def metrics(current_games, current_survivals, hof_survivals):
        return RunnerAdversarialMetrics(
            current_games=current_games,
            current_expected_games=6,
            current_survivals=current_survivals,
            current_normalized_score=0.5,
            hall_of_fame_games=2,
            hall_of_fame_expected_games=2,
            hall_of_fame_survivals=hof_survivals,
            hall_of_fame_normalized_score=0.5,
        )

    observed = {
        id(dirty): metrics(6, 6, 2),
        id(incomplete): metrics(5, 5, 2),
        id(lower_survival): metrics(6, 3, 0),
        id(higher_survival): metrics(6, 2, 2),
    }

    assert _self_runner_champion(
        [dirty, incomplete, lower_survival, higher_survival],
        observed,
        eligible_ids={id(incomplete), id(lower_survival), id(higher_survival)},
    ) is higher_survival
    assert _self_runner_champion(
        [dirty], observed, eligible_ids=set(),
    ) is None


def test_self_runner_champion_uses_hof_score_fitness_and_key_ties():
    from src.neat_evaluator import RunnerAdversarialMetrics
    from src.resilient_training import _self_runner_champion

    def metrics(*, current, hof, current_score, hof_score):
        return RunnerAdversarialMetrics(
            current_games=6,
            current_expected_games=6,
            current_survivals=current,
            current_normalized_score=current_score,
            hall_of_fame_games=2,
            hall_of_fame_expected_games=2,
            hall_of_fame_survivals=hof,
            hall_of_fame_normalized_score=hof_score,
        )

    lower_hof = SimpleNamespace(key=1, fitness=100.0)
    lower_score = SimpleNamespace(key=2, fitness=100.0)
    lower_fitness = SimpleNamespace(key=3, fitness=10.0)
    higher_key = SimpleNamespace(key=9, fitness=20.0)
    lower_key = SimpleNamespace(key=4, fitness=20.0)
    genomes = [lower_hof, lower_score, lower_fitness, higher_key, lower_key]
    observed = {
        id(lower_hof): metrics(
            current=4, hof=0, current_score=1.0, hof_score=1.0,
        ),
        id(lower_score): metrics(
            current=2, hof=2, current_score=0.4, hof_score=0.4,
        ),
        id(lower_fitness): metrics(
            current=2, hof=2, current_score=0.8, hof_score=0.8,
        ),
        id(higher_key): metrics(
            current=2, hof=2, current_score=0.8, hof_score=0.8,
        ),
        id(lower_key): metrics(
            current=2, hof=2, current_score=0.8, hof_score=0.8,
        ),
    }

    assert _self_runner_champion(
        genomes,
        observed,
        eligible_ids={id(genome) for genome in genomes},
    ) is lower_key


def test_self_runner_champion_rejects_nonfinite_or_invalid_metrics():
    from src.neat_evaluator import RunnerAdversarialMetrics
    from src.resilient_training import _self_runner_champion

    invalid_score = SimpleNamespace(key=1, fitness=10.0)
    invalid_survival = SimpleNamespace(key=2, fitness=10.0)
    invalid_fitness = SimpleNamespace(key=3, fitness=float("nan"))
    observed = {
        id(invalid_score): RunnerAdversarialMetrics(
            6, 6, 3, float("nan"), 2, 2, 1, 0.5,
        ),
        id(invalid_survival): RunnerAdversarialMetrics(
            6, 6, 7, 0.5, 2, 2, 1, 0.5,
        ),
        id(invalid_fitness): RunnerAdversarialMetrics(
            6, 6, 3, 0.5, 2, 2, 1, 0.5,
        ),
    }

    assert _self_runner_champion(
        [invalid_score, invalid_survival, invalid_fitness],
        observed,
        eligible_ids={
            id(invalid_score), id(invalid_survival), id(invalid_fitness),
        },
    ) is None


def test_self_runner_champion_accepts_complete_gen0_without_hof_games():
    from src.neat_evaluator import RunnerAdversarialMetrics
    from src.resilient_training import _self_runner_champion

    runner = SimpleNamespace(key=1, fitness=10.0)
    observed = {
        id(runner): RunnerAdversarialMetrics(
            current_games=6,
            current_expected_games=6,
            current_survivals=3,
            current_normalized_score=0.5,
            hall_of_fame_games=0,
            hall_of_fame_expected_games=0,
            hall_of_fame_survivals=0,
            hall_of_fame_normalized_score=0.0,
        )
    }

    assert _self_runner_champion(
        [runner], observed, eligible_ids={id(runner)},
    ) is runner


def test_self_runner_champion_requires_at_least_one_current_game():
    from src.neat_evaluator import RunnerAdversarialMetrics
    from src.resilient_training import _self_runner_champion

    runner = SimpleNamespace(key=1, fitness=10.0)
    observed = {
        id(runner): RunnerAdversarialMetrics(
            current_games=0,
            current_expected_games=0,
            current_survivals=0,
            current_normalized_score=0.0,
            hall_of_fame_games=2,
            hall_of_fame_expected_games=2,
            hall_of_fame_survivals=2,
            hall_of_fame_normalized_score=1.0,
        )
    }

    assert _self_runner_champion(
        [runner], observed, eligible_ids={id(runner)},
    ) is None


def test_balanced_route_runner_requires_exactly_one_of_three_survivals():
    from src.neat_evaluator import RunnerRouteGreedyMetrics
    from src.resilient_training import _balanced_route_runner_champion

    zero = SimpleNamespace(key=1, fitness=100.0)
    balanced_lower = SimpleNamespace(key=2, fitness=20.0)
    balanced_higher = SimpleNamespace(key=3, fitness=30.0)
    too_strong = SimpleNamespace(key=4, fitness=200.0)
    dirty = SimpleNamespace(key=5, fitness=300.0)
    genomes = [zero, balanced_lower, balanced_higher, too_strong, dirty]
    metrics = {
        id(zero): RunnerRouteGreedyMetrics(3, 0, 0.2),
        id(balanced_lower): RunnerRouteGreedyMetrics(3, 1, 0.8),
        id(balanced_higher): RunnerRouteGreedyMetrics(3, 1, 0.5),
        id(too_strong): RunnerRouteGreedyMetrics(3, 2, 0.9),
        id(dirty): RunnerRouteGreedyMetrics(3, 1, 1.0),
    }
    original_fitness = [genome.fitness for genome in genomes]

    assert _balanced_route_runner_champion(
        genomes,
        metrics,
        eligible_ids={
            id(zero), id(balanced_lower), id(balanced_higher), id(too_strong),
        },
        expected_games=3,
    ) is balanced_higher
    assert [genome.fitness for genome in genomes] == original_fitness
    assert _balanced_route_runner_champion(
        [zero, too_strong, dirty],
        metrics,
        eligible_ids={id(zero), id(too_strong)},
        expected_games=3,
    ) is None


def test_balanced_route_runner_uses_score_then_key_after_fitness():
    from src.neat_evaluator import RunnerRouteGreedyMetrics
    from src.resilient_training import _balanced_route_runner_champion

    lower_score = SimpleNamespace(key=1, fitness=10.0)
    higher_key = SimpleNamespace(key=9, fitness=10.0)
    lower_key = SimpleNamespace(key=3, fitness=10.0)
    genomes = [lower_score, higher_key, lower_key]
    metrics = {
        id(lower_score): RunnerRouteGreedyMetrics(3, 1, 0.5),
        id(higher_key): RunnerRouteGreedyMetrics(3, 1, 0.7),
        id(lower_key): RunnerRouteGreedyMetrics(3, 1, 0.7),
    }

    assert _balanced_route_runner_champion(
        genomes,
        metrics,
        eligible_ids={id(genome) for genome in genomes},
        expected_games=3,
    ) is lower_key
    assert _balanced_route_runner_champion(
        genomes,
        metrics,
        eligible_ids={id(genome) for genome in genomes},
        expected_games=2,
    ) is None
def _sample_config_and_genome():
    import neat

    from src.checkpoint_io import load_neat_config

    cfg = load_neat_config()
    genome = next(iter(neat.Population(cfg).population.values()))
    return cfg, genome


def _genome_variant(base, *, key: int, weight: float):
    genome = copy.deepcopy(base)
    genome.key = key
    genome.fitness = float(key)
    connection_key = sorted(genome.connections)[0]
    genome.connections[connection_key].weight = weight
    return genome


def test_hall_of_fame_fingerprint_is_key_fitness_and_order_neutral():
    from src.resilient_training import _genome_behavior_fingerprint

    cfg, original = _sample_config_and_genome()
    equivalent = copy.deepcopy(original)
    equivalent.key = int(original.key) + 1000
    equivalent.fitness = 9999.0
    equivalent.nodes = dict(reversed(tuple(equivalent.nodes.items())))
    equivalent.connections = dict(
        reversed(tuple(equivalent.connections.items()))
    )

    equivalent.connections[
        sorted(equivalent.connections)[0]
    ].innovation += 1000

    assert _genome_behavior_fingerprint(equivalent, cfg) == (
        _genome_behavior_fingerprint(original, cfg)
    )


def test_hall_of_fame_fingerprint_covers_behavioral_gene_fields():
    from src.resilient_training import _genome_behavior_fingerprint

    cfg, original = _sample_config_and_genome()
    original_fingerprint = _genome_behavior_fingerprint(original, cfg)
    variants = []

    changed_weight = copy.deepcopy(original)
    changed_weight.connections[
        sorted(changed_weight.connections)[0]
    ].weight += 0.25
    variants.append(changed_weight)

    changed_enabled = copy.deepcopy(original)
    changed_enabled.connections[
        sorted(changed_enabled.connections)[0]
    ].enabled = not changed_enabled.connections[
        sorted(changed_enabled.connections)[0]
    ].enabled
    variants.append(changed_enabled)

    changed_bias = copy.deepcopy(original)
    changed_bias.nodes[sorted(changed_bias.nodes)[0]].bias += 0.25
    variants.append(changed_bias)

    changed_response = copy.deepcopy(original)
    changed_response.nodes[sorted(changed_response.nodes)[0]].response += 0.25
    variants.append(changed_response)

    changed_activation = copy.deepcopy(original)
    changed_activation.nodes[
        sorted(changed_activation.nodes)[0]
    ].activation = "sigmoid"
    variants.append(changed_activation)

    changed_topology = copy.deepcopy(original)
    del changed_topology.connections[sorted(changed_topology.connections)[0]]
    variants.append(changed_topology)

    assert all(
        _genome_behavior_fingerprint(genome, cfg) != original_fingerprint
        for genome in variants
    )


def test_hall_of_fame_fingerprint_ignores_nonexecuted_gene_fields():
    from src.resilient_training import _genome_behavior_fingerprint

    cfg, original = _sample_config_and_genome()

    changed_time_constant = copy.deepcopy(original)
    changed_time_constant.nodes[
        sorted(changed_time_constant.nodes)[0]
    ].time_constant += 100.0
    assert _genome_behavior_fingerprint(changed_time_constant, cfg) == (
        _genome_behavior_fingerprint(original, cfg)
    )

    disabled = copy.deepcopy(original)
    disabled_key = sorted(disabled.connections)[0]
    disabled.connections[disabled_key].enabled = False
    changed_disabled_weight = copy.deepcopy(disabled)
    changed_disabled_weight.connections[disabled_key].weight += 100.0
    assert _genome_behavior_fingerprint(changed_disabled_weight, cfg) == (
        _genome_behavior_fingerprint(disabled, cfg)
    )

    dead_node = copy.deepcopy(original)
    new_node_key = max(dead_node.nodes) + 1000
    new_node = copy.deepcopy(dead_node.nodes[sorted(dead_node.nodes)[0]])
    new_node.key = new_node_key
    new_node.bias += 100.0
    dead_node.nodes[new_node_key] = new_node
    assert _genome_behavior_fingerprint(dead_node, cfg) == (
        _genome_behavior_fingerprint(original, cfg)
    )


def test_hall_of_fame_refreshes_duplicate_without_mutating_input_state():
    from src.resilient_training import (
        _genome_behavior_fingerprint,
        _updated_hall_of_fame,
    )

    cfg, base = _sample_config_and_genome()
    first = _genome_variant(base, key=1, weight=1.0)
    second = _genome_variant(base, key=2, weight=2.0)
    repeated_first = copy.deepcopy(first)
    repeated_first.key = 99
    repeated_first.fitness = 12345.0
    runner_old = _genome_variant(base, key=3, weight=3.0)
    runner_new = _genome_variant(base, key=4, weight=4.0)
    state = {
        "hall_of_fame": {
            "chaser": [(0, first), (1, second)],
            "runner": [(0, runner_old)],
        }
    }
    before = pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL)

    updated = _updated_hall_of_fame(
        state, 2, repeated_first, runner_new, config=cfg,
    )

    assert pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL) == before
    assert [generation for generation, _genome in updated["chaser"]] == [1, 2]
    assert [
        _genome_behavior_fingerprint(genome, cfg)
        for _generation, genome in updated["chaser"]
    ] == [
        _genome_behavior_fingerprint(second, cfg),
        _genome_behavior_fingerprint(repeated_first, cfg),
    ]
    assert [generation for generation, _genome in updated["runner"]] == [0, 2]


def test_hall_of_fame_duplicate_does_not_evict_unique_structure():
    from config.game_config import HALL_OF_FAME_SIZE
    from src.resilient_training import (
        _genome_behavior_fingerprint,
        _updated_hall_of_fame,
    )

    cfg, base = _sample_config_and_genome()
    unique = [
        _genome_variant(base, key=index, weight=float(index))
        for index in range(HALL_OF_FAME_SIZE)
    ]
    state = {
        "hall_of_fame": {
            "chaser": list(enumerate(unique)),
            "runner": [],
        }
    }
    repeated_oldest = copy.deepcopy(unique[0])
    repeated_oldest.key = 100
    repeated_oldest.fitness = -1.0

    refreshed = _updated_hall_of_fame(
        state,
        HALL_OF_FAME_SIZE,
        repeated_oldest,
        repeated_oldest,
        config=cfg,
    )

    assert len(refreshed["chaser"]) == HALL_OF_FAME_SIZE
    assert [generation for generation, _genome in refreshed["chaser"]] == [
        *range(1, HALL_OF_FAME_SIZE),
        HALL_OF_FAME_SIZE,
    ]
    assert {
        _genome_behavior_fingerprint(genome, cfg)
        for _generation, genome in refreshed["chaser"]
    } == {
        _genome_behavior_fingerprint(genome, cfg) for genome in unique
    }

    ninth = _genome_variant(base, key=101, weight=99.0)
    extended = _updated_hall_of_fame(
        {"hall_of_fame": refreshed},
        HALL_OF_FAME_SIZE + 1,
        ninth,
        ninth,
        config=cfg,
    )
    assert len(extended["chaser"]) == HALL_OF_FAME_SIZE
    assert [generation for generation, _genome in extended["chaser"]] == [
        *range(2, HALL_OF_FAME_SIZE + 2),
    ]


def test_hall_of_fame_dedup_is_stable_across_pickle_resume():
    from src.resilient_training import _updated_hall_of_fame

    cfg, base = _sample_config_and_genome()
    chaser = _genome_variant(base, key=1, weight=1.0)
    runner = _genome_variant(base, key=2, weight=2.0)
    state = {
        "hall_of_fame": {
            "chaser": [(0, chaser)],
            "runner": [(0, runner)],
        }
    }
    restored = pickle.loads(pickle.dumps(state, protocol=pickle.HIGHEST_PROTOCOL))

    once = _updated_hall_of_fame(
        restored, 1, chaser, runner, config=cfg,
    )
    twice = _updated_hall_of_fame(
        {"hall_of_fame": once}, 1, chaser, runner, config=cfg,
    )

    assert [generation for generation, _genome in once["chaser"]] == [1]
    assert [generation for generation, _genome in twice["chaser"]] == [1]
    assert [generation for generation, _genome in once["runner"]] == [1]
    assert [generation for generation, _genome in twice["runner"]] == [1]


def test_navigation_anchor_is_reinjected_after_reproduction():
    import copy
    import neat

    from src.checkpoint_io import load_neat_config
    from src.resilient_training import _reinject_navigation_anchor

    cfg = load_neat_config()
    population = neat.Population(cfg)
    anchor = copy.deepcopy(population.population[min(population.population)])
    for connection in anchor.connections.values():
        connection.weight = 17.0

    injected_id = _reinject_navigation_anchor(population, cfg, anchor)
    injected = population.population[injected_id]

    assert injected is not anchor
    assert injected.key == injected_id
    assert all(connection.weight == 17.0 for connection in injected.connections.values())


def test_training_lock_rejects_second_writer(tmp_path):
    from src.run_layout import TrainingLock, TrainingLockedError

    lock_path = tmp_path / ".training.lock"
    with TrainingLock(lock_path):
        with pytest.raises(TrainingLockedError, match="already locked"):
            with TrainingLock(lock_path):
                pass


def test_legacy_migration_preserves_source_files(tmp_path):
    from src.run_layout import migrate_legacy_checkpoints

    legacy = tmp_path / "checkpoints"
    legacy.mkdir()
    original = legacy / "chaser_final.pkl"
    original.write_bytes(b"legacy-bytes")
    before = sha256_file(original)

    migration = migrate_legacy_checkpoints(legacy, tmp_path / "runs")

    assert sha256_file(original) == before
    copied = migration / "checkpoints" / original.name
    assert copied.read_bytes() == b"legacy-bytes"
    assert (migration / "migration.json").is_file()


def test_worker_crash_retries_same_generation(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    state_path = tmp_path / "run" / "training_state.pkl"
    states = iter([
        ({"next_generation": 0}, {}),
        ({"next_generation": 0}, {}),
        ({"next_generation": 1}, {}),
    ])
    launches = []

    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: next(states),
    )

    def launch(_command, **_kwargs):
        launches.append(True)
        return SimpleNamespace(returncode=1 if len(launches) == 1 else 0)

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=launch,
    )

    assert len(launches) == 2


def test_worker_attempt_diagnostics_preserve_failed_process_evidence(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text('{"next_generation": 0}\n', encoding="utf-8")
    states = iter([
        ({"next_generation": 0}, {}),
        ({"next_generation": 0}, {}),
        ({"next_generation": 1}, {}),
    ])
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: next(states),
    )
    launches = 0

    def launch(_command, **_kwargs):
        nonlocal launches
        launches += 1
        if launches == 1:
            return SimpleNamespace(
                returncode=3221225477,
                stdout="[train-safe-worker] pid=9876\nworker stdout\n",
                stderr="worker stderr\n",
                pid=4321,
            )
        return SimpleNamespace(
            returncode=0,
            stdout="committed\n",
            stderr="",
            pid=4322,
        )

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=launch,
    )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempts = sorted(path for path in attempt_root.iterdir() if path.is_dir())
    assert len(attempts) == 2
    failed = json.loads((attempts[0] / "attempt.json").read_text("utf-8"))
    assert failed["generation"] == 0
    assert failed["attempt_sequence"] == 1
    assert failed["supervisor_attempt"] == 1
    assert failed["launcher_pid"] == 4321
    assert failed["worker_pid"] == 9876
    assert failed["timed_out"] is False
    assert failed["returncode"] == 3221225477
    assert failed["returncode_hex"] == "0xC0000005"
    assert failed["manifest_sha256_before"] == sha256_file(manifest_path)
    assert failed["manifest_sha256_after"] == sha256_file(manifest_path)
    assert (attempts[0] / "stdout.log").read_text("utf-8") == (
        "[train-safe-worker] pid=9876\nworker stdout\n"
    )
    assert (attempts[0] / "stderr.log").read_text("utf-8") == "worker stderr\n"
    assert failed["stdout_sha256"] == sha256_file(attempts[0] / "stdout.log")
    assert failed["stderr_sha256"] == sha256_file(attempts[0] / "stderr.log")


def test_worker_process_evidence_captures_launcher_pid_and_both_streams(tmp_path):
    import src.resilient_training as resilient_training

    result = resilient_training._launch_process_with_evidence(
        [
            sys.executable,
            "-c",
            (
                "import os,sys; "
                "print(f'pid={os.getpid()}'); "
                "print('stderr-line', file=sys.stderr)"
            ),
        ],
        cwd=str(tmp_path),
        env=os.environ.copy(),
        timeout=30,
    )

    assert result.returncode == 0
    assert isinstance(result.pid, int) and result.pid > 0
    reported_pid = int(result.stdout.removeprefix("pid=").strip())
    assert reported_pid > 0
    assert result.stderr == "stderr-line\n"


def test_worker_process_timeout_preserves_pid_and_partial_streams(tmp_path):
    import src.resilient_training as resilient_training

    with pytest.raises(resilient_training.subprocess.TimeoutExpired) as caught:
        resilient_training._launch_process_with_evidence(
            [
                sys.executable,
                "-u",
                "-c",
                (
                    "import sys,time; "
                    "print('before-timeout'); "
                    "print('timeout-stderr', file=sys.stderr); "
                    "time.sleep(1)"
                ),
            ],
            cwd=str(tmp_path),
            env=os.environ.copy(),
            timeout=0.05,
        )

    error = caught.value
    assert isinstance(error.pid, int) and error.pid > 0
    assert error.stdout == "before-timeout\n"
    assert error.stderr == "timeout-stderr\n"


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object contract")
def test_worker_timeout_terminates_descendant_process_tree(tmp_path):
    import src.resilient_training as resilient_training

    child_code = (
        "import subprocess,sys,time; "
        "subprocess.Popen([sys._base_executable,'-u','-c',"
        "'import time; print(\\\"grandchild-ready\\\", flush=True); time.sleep(5)']); "
        "print('worker-ready', flush=True); time.sleep(5)"
    )
    started = time.monotonic()
    with pytest.raises(resilient_training.subprocess.TimeoutExpired) as caught:
        resilient_training._launch_process_with_evidence(
            [sys._base_executable, "-u", "-c", child_code],
            cwd=str(tmp_path),
            env=os.environ.copy(),
            timeout=0.2,
        )
    elapsed = time.monotonic() - started

    assert elapsed < 2.0
    assert "worker-ready" in caught.value.stdout
    assert "grandchild-ready" in caught.value.stdout


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object contract")
def test_worker_tree_dies_when_supervisor_is_terminated(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    attempt_root = tmp_path / "attempt"
    worker_pid_path = tmp_path / "worker.pid"
    worker_code = (
        "import os,time; from pathlib import Path; "
        f"Path({str(worker_pid_path)!r}).write_text(str(os.getpid()),encoding='utf-8'); "
        "print('worker-started',flush=True); time.sleep(30)"
    )
    supervisor_code = (
        f"import os,sys; sys.path[:0]={sys.path!r}; from pathlib import Path; "
        "from src.resilient_training import "
        "WorkerAttemptFiles,_launch_process_with_evidence,_record_worker_launch; "
        f"root=Path({str(attempt_root)!r}); root.mkdir(exist_ok=True); "
        "files=WorkerAttemptFiles(root,root/'stdout.log',root/'stderr.log'); "
        f"command=[sys._base_executable,'-u','-c',{worker_code!r}]; "
        "_launch_process_with_evidence(command,cwd=os.getcwd(),env=os.environ.copy(),"
        "timeout=60,stdout_path=files.stdout_path,stderr_path=files.stderr_path,"
        "on_started=lambda pid:_record_worker_launch(attempt_files=files,pid=pid,"
        "generation=0,attempt_sequence=1,supervisor_attempt=1))"
    )
    attempt_root.mkdir()
    (attempt_root / "attempt-start.json").write_text("{}\n", encoding="utf-8")
    supervisor = subprocess.Popen(
        [sys._base_executable, "-u", "-c", supervisor_code],
        cwd=str(project_root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    def process_is_alive(pid):
        synchronize = 0x00100000
        handle = ctypes.windll.kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return False
        try:
            return ctypes.windll.kernel32.WaitForSingleObject(handle, 0) == 0x102
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)

    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not worker_pid_path.is_file():
            time.sleep(0.02)
        if not worker_pid_path.is_file():
            stdout, stderr = supervisor.communicate(timeout=5)
            pytest.fail(
                f"worker did not start; stdout={stdout!r}; stderr={stderr!r}"
            )
        worker_pid = int(worker_pid_path.read_text("utf-8"))
        assert process_is_alive(worker_pid)
        supervisor.kill()
        supervisor.communicate(timeout=5)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and process_is_alive(worker_pid):
            time.sleep(0.02)
        assert process_is_alive(worker_pid) is False
        assert (attempt_root / "attempt-start.json").is_file()
        assert (attempt_root / "attempt-launch.json").is_file()
        assert "worker-started" in (attempt_root / "stdout.log").read_text("utf-8")
    finally:
        if supervisor.poll() is None:
            supervisor.kill()
            supervisor.communicate(timeout=5)
        if worker_pid_path.is_file():
            worker_pid = int(worker_pid_path.read_text("utf-8"))
            if process_is_alive(worker_pid):
                subprocess.run(
                    ["taskkill", "/PID", str(worker_pid), "/T", "/F"],
                    capture_output=True,
                    check=False,
                    timeout=5,
                )


@pytest.mark.skipif(os.name != "nt", reason="Windows pre-Job launch gate contract")
def test_worker_exits_if_supervisor_dies_before_job_assignment(tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    attempt_root = tmp_path / "attempt"
    attempt_root.mkdir()
    stdout_path = attempt_root / "stdout.log"
    stderr_path = attempt_root / "stderr.log"
    gate_path = attempt_root / "launch-ready"
    state_path = tmp_path / "state-never-read.pkl"
    supervisor_code = (
        f"import os,sys,time; sys.path[:0]={sys.path!r}; from pathlib import Path; "
        "import src.resilient_training as rt; "
        "rt._create_process_tree_owner=lambda process: time.sleep(30); "
        "env=os.environ.copy(); "
        f"env['TRAIN_SAFE_LAUNCH_GATE']={str(gate_path)!r}; "
        "env['TRAIN_SAFE_SUPERVISOR_PID']=str(os.getpid()); "
        f"rt._launch_process_with_evidence([{sys.executable!r},'-u','-m',"
        f"'src.resilient_training','--worker',{str(state_path)!r}],"
        f"cwd={str(project_root)!r},env=env,timeout=60,"
        f"stdout_path={str(stdout_path)!r},stderr_path={str(stderr_path)!r},"
        f"launch_gate_path={str(gate_path)!r})"
    )
    supervisor = subprocess.Popen(
        [sys._base_executable, "-u", "-c", supervisor_code],
        cwd=str(project_root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    def process_is_alive(pid):
        synchronize = 0x00100000
        handle = ctypes.windll.kernel32.OpenProcess(synchronize, False, pid)
        if not handle:
            return False
        try:
            return ctypes.windll.kernel32.WaitForSingleObject(handle, 0) == 0x102
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)

    worker_pid = None
    try:
        deadline = time.monotonic() + 5
        marker = "[train-safe-worker] pid="
        while time.monotonic() < deadline:
            if stdout_path.is_file():
                output = stdout_path.read_text("utf-8", errors="replace")
                if marker in output:
                    worker_pid = int(output.split(marker, 1)[1].splitlines()[0])
                    break
            time.sleep(0.02)
        assert worker_pid is not None
        assert process_is_alive(worker_pid)
        assert not gate_path.exists()
        supervisor.kill()
        supervisor.communicate(timeout=5)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and process_is_alive(worker_pid):
            time.sleep(0.02)
        assert process_is_alive(worker_pid) is False
        assert not state_path.exists()
        assert not gate_path.exists()
    finally:
        if supervisor.poll() is None:
            supervisor.kill()
            supervisor.communicate(timeout=5)
        if worker_pid is not None and process_is_alive(worker_pid):
            subprocess.run(
                ["taskkill", "/PID", str(worker_pid), "/T", "/F"],
                capture_output=True,
                check=False,
                timeout=5,
            )


def test_worker_process_streams_evidence_before_exit(tmp_path):
    import src.resilient_training as resilient_training

    stdout_path = tmp_path / "stdout.log"
    stderr_path = tmp_path / "stderr.log"
    result = {}

    def launch():
        try:
            result["value"] = resilient_training._launch_process_with_evidence(
                [
                    sys.executable,
                    "-u",
                    "-c",
                    (
                        "import sys,time; "
                        "print('live-stdout', flush=True); "
                        "print('live-stderr', file=sys.stderr, flush=True); "
                        "time.sleep(0.5)"
                    ),
                ],
                cwd=str(tmp_path),
                env=os.environ.copy(),
                timeout=30,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )
        except BaseException as error:
            result["error"] = error

    thread = threading.Thread(target=launch)
    thread.start()
    deadline = time.monotonic() + 3
    observed_while_running = False
    while time.monotonic() < deadline:
        if (
            thread.is_alive()
            and stdout_path.is_file()
            and stderr_path.is_file()
            and stdout_path.read_text("utf-8") == "live-stdout\n"
            and stderr_path.read_text("utf-8") == "live-stderr\n"
        ):
            observed_while_running = True
            break
        time.sleep(0.02)
    thread.join(timeout=3)

    assert "error" not in result
    assert observed_while_running is True
    assert result["value"].stdout == "live-stdout\n"
    assert result["value"].stderr == "live-stderr\n"


def test_worker_process_second_log_open_failure_leaves_no_false_stdout(tmp_path):
    import src.resilient_training as resilient_training

    stdout_path = tmp_path / "stdout.log"
    stderr_path = tmp_path / "stderr.log"
    stderr_path.write_text("existing evidence\n", encoding="utf-8")

    with pytest.raises(FileExistsError):
        resilient_training._launch_process_with_evidence(
            [sys.executable, "-c", "print('must not run')"],
            cwd=str(tmp_path),
            env=os.environ.copy(),
            timeout=30,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
        )

    assert stdout_path.exists() is False
    assert stderr_path.read_text("utf-8") == "existing evidence\n"


def test_worker_process_single_log_path_still_returns_text(tmp_path):
    import src.resilient_training as resilient_training

    stdout_path = tmp_path / "stdout.log"
    result = resilient_training._launch_process_with_evidence(
        [
            sys.executable,
            "-c",
            "import sys; print('out'); print('err', file=sys.stderr)",
        ],
        cwd=str(tmp_path),
        env=os.environ.copy(),
        timeout=30,
        stdout_path=stdout_path,
    )

    assert result.stdout == "out\n"
    assert result.stderr == "err\n"


def test_worker_loop_uses_evidence_launcher_by_default(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    (run_root / "manifest.json").write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    states = iter([
        ({"next_generation": 0}, {}),
        ({"next_generation": 1}, {}),
    ])
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: next(states),
    )
    calls = []

    def launch(command, **kwargs):
        calls.append((command, kwargs))
        assert kwargs["env"]["PYTHONIOENCODING"] == "utf-8:backslashreplace"
        stdout_path = Path(kwargs["stdout_path"])
        stderr_path = Path(kwargs["stderr_path"])
        assert stdout_path.parent == stderr_path.parent
        assert (stdout_path.parent / "attempt-start.json").is_file()
        kwargs["on_spawned"](1357)
        spawn_payload = json.loads(
            (stdout_path.parent / "attempt-spawn.json").read_text("utf-8")
        )
        assert spawn_payload["launcher_pid"] == 1357
        assert spawn_payload["containment_ready"] is False
        kwargs["on_started"](1357)
        launch_payload = json.loads(
            (stdout_path.parent / "attempt-launch.json").read_text("utf-8")
        )
        assert launch_payload["launcher_pid"] == 1357
        assert not stdout_path.exists()
        assert not stderr_path.exists()
        stdout_path.write_text(
            "[train-safe-worker] pid=2468\ncommitted\n",
            encoding="utf-8",
        )
        stderr_path.write_text("", encoding="utf-8")
        return resilient_training.WorkerProcessEvidence(
            returncode=0,
            stdout="[train-safe-worker] pid=2468\ncommitted\n",
            stderr="",
            pid=1357,
        )

    monkeypatch.setattr(
        resilient_training,
        "_launch_process_with_evidence",
        launch,
    )

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=None,
    )

    assert len(calls) == 1
    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert payload["launcher_pid"] == 1357
    assert payload["worker_pid"] == 2468
    assert payload["returncode"] == 0


def test_worker_launcher_kills_and_reaps_on_base_exception(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    class FakeProcess:
        pid = 4321
        returncode = None

        def __init__(self):
            self.communicate_calls = 0
            self.killed = False

        def communicate(self, timeout=None):
            self.communicate_calls += 1
            if self.communicate_calls == 1:
                raise KeyboardInterrupt
            self.returncode = -9
            return ("partial stdout\n", "partial stderr\n")

        def kill(self):
            self.killed = True

    process = FakeProcess()
    monkeypatch.setattr(
        resilient_training.subprocess,
        "Popen",
        lambda *_args, **_kwargs: process,
    )

    with pytest.raises(KeyboardInterrupt):
        resilient_training._launch_process_with_evidence(
            [sys.executable, "worker"],
            cwd=str(tmp_path),
            env=os.environ.copy(),
            timeout=30,
        )

    assert process.killed is True
    assert process.communicate_calls == 2


def test_worker_launch_gate_opens_only_after_tree_owner_and_launch_journal(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    gate_path = tmp_path / "launch-ready"
    events = []

    class FakeOwner:
        def close(self):
            events.append("owner-close")

    class FakeProcess:
        pid = 4321
        returncode = 0

        def communicate(self, timeout=None):
            assert gate_path.read_text("utf-8") == "ready\n"
            events.append("communicate")
            return ("", "")

        def kill(self):
            raise AssertionError("successful gated worker must not be killed")

    monkeypatch.setattr(
        resilient_training.subprocess,
        "Popen",
        lambda *_args, **_kwargs: FakeProcess(),
    )

    def create_owner(_process):
        assert not gate_path.exists()
        events.append("owner")
        return FakeOwner()

    monkeypatch.setattr(
        resilient_training,
        "_create_process_tree_owner",
        create_owner,
    )

    def on_started(_pid):
        assert not gate_path.exists()
        events.append("journal")

    result = resilient_training._launch_process_with_evidence(
        [sys.executable, "worker"],
        cwd=str(tmp_path),
        env=os.environ.copy(),
        timeout=30,
        on_started=on_started,
        launch_gate_path=gate_path,
    )

    assert result.returncode == 0
    assert events[:3] == ["owner", "journal", "communicate"]


def test_worker_launch_gate_rejects_a_dead_supervisor(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    gate_path = tmp_path / "missing-gate"
    monkeypatch.setenv("TRAIN_SAFE_LAUNCH_GATE", str(gate_path))
    monkeypatch.setenv("TRAIN_SAFE_SUPERVISOR_PID", "1234")
    monkeypatch.setattr(
        resilient_training,
        "_process_is_alive",
        lambda _pid: False,
    )

    assert resilient_training._wait_for_worker_launch_gate() is False


def test_worker_launch_gate_rejects_direct_unsupervised_entry(monkeypatch):
    import src.resilient_training as resilient_training

    monkeypatch.delenv("TRAIN_SAFE_LAUNCH_GATE", raising=False)
    monkeypatch.delenv("TRAIN_SAFE_SUPERVISOR_PID", raising=False)

    assert resilient_training._wait_for_worker_launch_gate() is False


def test_successful_worker_attempt_verifies_manifest_advancement(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )

    def load_state(_path, **_kwargs):
        manifest = json.loads(manifest_path.read_text("utf-8"))
        return {"next_generation": manifest["next_generation"]}, manifest

    monkeypatch.setattr(resilient_training, "_load_state", load_state)

    def launch(_command, **_kwargs):
        Path(_kwargs["stdout_path"]).write_text("committed\n", encoding="utf-8")
        Path(_kwargs["stderr_path"]).write_text("", encoding="utf-8")
        manifest_path.write_text(
            '{"next_generation": 1}\n',
            encoding="utf-8",
        )
        return resilient_training.WorkerProcessEvidence(
            returncode=0,
            stdout="committed\n",
            stderr="",
            pid=1234,
        )

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=launch,
    )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert payload["process_status"] == "succeeded"
    assert payload["commit_verified"] is True
    assert payload["manifest_sha256_before"] != payload["manifest_sha256_after"]
    assert payload["manifest_sha256_after"] == sha256_file(manifest_path)


def test_zero_exit_without_commit_is_recorded_as_unverified(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: ({"next_generation": 0}, {}),
    )

    with pytest.raises(RuntimeError, match="did not commit"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=lambda _command, **_kwargs: SimpleNamespace(
                returncode=0,
                stdout="exited cleanly without commit\n",
                stderr="",
                pid=1234,
            ),
        )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert payload["process_status"] == "unverified"
    assert payload["commit_verified"] is False
    assert payload["returncode"] == 0


def test_zero_exit_with_invalid_committed_state_is_recorded_as_unverified(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    calls = 0

    def load_state(_path, **_kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return {"next_generation": 0}, {}
        raise ValueError("synthetic committed state failure")

    monkeypatch.setattr(resilient_training, "_load_state", load_state)

    with pytest.raises(ValueError, match="synthetic committed state failure"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=lambda _command, **_kwargs: SimpleNamespace(
                returncode=0,
                stdout="committed marker without valid state\n",
                stderr="",
                pid=1234,
            ),
        )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert payload["process_status"] == "unverified"
    assert payload["commit_verified"] is False
    assert payload["supervisor_error_type"] == "ValueError"
    assert payload["supervisor_error_message"] == (
        "synthetic committed state failure"
    )


@pytest.mark.parametrize(
    ("outcome", "expected_status"),
    [
        ("nonzero", "failed"),
        ("timeout", "timed_out"),
        ("capture_error", "capture_error"),
    ],
)
def test_abnormal_worker_exit_accepts_an_already_committed_generation(
        monkeypatch,
        tmp_path,
        outcome,
        expected_status,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )

    def load_state(_path, **_kwargs):
        manifest = json.loads(manifest_path.read_text("utf-8"))
        return {"next_generation": manifest["next_generation"]}, manifest

    monkeypatch.setattr(resilient_training, "_load_state", load_state)
    launches = 0

    def launch(command, **_kwargs):
        nonlocal launches
        launches += 1
        manifest_path.write_text(
            '{"next_generation": 1}\n',
            encoding="utf-8",
        )
        if outcome == "capture_error":
            _kwargs["on_spawned"](4321)
            _kwargs["on_started"](4321)
            raise OSError("capture failed after commit")
        if outcome == "timeout":
            error = resilient_training.subprocess.TimeoutExpired(
                command,
                300,
                output="committed before timeout\n",
                stderr="",
            )
            error.pid = 4321
            raise error
        return SimpleNamespace(
            returncode=3221225477,
            stdout="committed before native exit\n",
            stderr="",
            pid=4321,
        )

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=launch,
    )

    assert launches == 1
    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert payload["process_status"] == expected_status
    assert payload["commit_verified"] is True


def test_worker_attempt_final_record_cannot_be_overwritten(tmp_path):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text("{}\n", encoding="utf-8")
    attempt = resilient_training._begin_worker_attempt(
        run_root=run_root,
        generation=0,
        attempt_sequence=1,
        supervisor_attempt=1,
        timeout_seconds=300,
        started_at_utc="2026-08-11T00:00:00+00:00",
        manifest_sha256_before=sha256_file(manifest_path),
        command=[sys.executable, "worker"],
    )
    arguments = {
        "attempt_files": attempt,
        "generation": 0,
        "attempt_sequence": 1,
        "supervisor_attempt": 1,
        "pid": 1234,
        "timeout_seconds": 300,
        "timed_out": False,
        "returncode": 1,
        "stdout": "first\n",
        "stderr": "failure\n",
        "started_at_utc": "2026-08-11T00:00:00+00:00",
        "duration_seconds": 1.0,
        "manifest_sha256_before": sha256_file(manifest_path),
        "manifest_path": manifest_path,
        "process_status": "failed",
        "commit_verified": False,
    }
    resilient_training._record_worker_attempt(**arguments)
    record_path = attempt.directory / "attempt.json"
    original_hash = sha256_file(record_path)

    with pytest.raises(FileExistsError, match="attempt.json"):
        resilient_training._record_worker_attempt(**arguments)

    assert sha256_file(record_path) == original_hash


def test_worker_timeout_retries_same_generation(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    state_path = tmp_path / "run" / "training_state.pkl"
    states = iter([
        ({"next_generation": 0}, {}),
        ({"next_generation": 0}, {}),
        ({"next_generation": 1}, {}),
        ({"next_generation": 1}, {}),
        ({"next_generation": 2}, {}),
    ])
    timeouts = []
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: next(states),
    )

    def launch(command, **_kwargs):
        timeouts.append(_kwargs["timeout"])
        if len(timeouts) == 1:
            error = resilient_training.subprocess.TimeoutExpired(
                command,
                300,
                output=b"[train-safe-worker] pid=8765\npartial stdout\n",
                stderr=b"partial stderr\n",
            )
            error.pid = 7654
            raise error
        return SimpleNamespace(returncode=0)

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=2,
        launch=launch,
    )

    assert resilient_training.GENERATION_TIMEOUT_SECONDS == 300
    assert resilient_training.GENERATION_RETRY_TIMEOUT_SECONDS == 600
    assert timeouts == [300, 600, 300]

    gen0_root = (
        state_path.parent / "metadata" / "training-attempts" / "gen000000"
    )
    gen0_attempts = sorted(path for path in gen0_root.iterdir() if path.is_dir())
    assert len(gen0_attempts) == 2
    timed_out = json.loads(
        (gen0_attempts[0] / "attempt.json").read_text("utf-8")
    )
    retried = json.loads(
        (gen0_attempts[1] / "attempt.json").read_text("utf-8")
    )
    assert timed_out["timed_out"] is True
    assert timed_out["timeout_seconds"] == 300
    assert timed_out["launcher_pid"] == 7654
    assert timed_out["worker_pid"] == 8765
    assert retried["supervisor_attempt"] == 2
    assert retried["timeout_seconds"] == 600
    gen1_root = (
        state_path.parent / "metadata" / "training-attempts" / "gen000001"
    )
    gen1_attempt = next(path for path in gen1_root.iterdir() if path.is_dir())
    next_generation = json.loads(
        (gen1_attempt / "attempt.json").read_text("utf-8")
    )
    assert next_generation["supervisor_attempt"] == 1
    assert next_generation["timeout_seconds"] == 300


def test_worker_loop_persists_real_timeout_partial_streams(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    (run_root / "manifest.json").write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(resilient_training, "GENERATION_TIMEOUT_SECONDS", 0.1)
    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 1)
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: ({"next_generation": 0}, {}),
    )
    real_launcher = resilient_training._launch_process_with_evidence

    def launch(_command, **kwargs):
        return real_launcher(
            [
                sys._base_executable,
                "-u",
                "-c",
                (
                    "import sys,time; print('partial-out',flush=True); "
                    "print('partial-err',file=sys.stderr,flush=True); time.sleep(5)"
                ),
            ],
            **kwargs,
        )

    with pytest.raises(RuntimeError, match="timed out 1 consecutive times"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=launch,
        )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    stdout_path = attempt / "stdout.log"
    stderr_path = attempt / "stderr.log"
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert stdout_path.read_text("utf-8") == "partial-out\n"
    assert stderr_path.read_text("utf-8") == "partial-err\n"
    assert payload["stdout_sha256"] == sha256_file(stdout_path)
    assert payload["stderr_sha256"] == sha256_file(stderr_path)
    assert payload["process_status"] == "timed_out"
    assert payload["commit_verified"] is False


def test_worker_attempt_sequence_survives_new_supervisor_without_overwrite(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    (run_root / "manifest.json").write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 1)
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: ({"next_generation": 0}, {}),
    )

    with pytest.raises(RuntimeError, match="gen0 failed 1 consecutive times"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=lambda _command, **_kwargs: SimpleNamespace(returncode=1),
        )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    first = next(path for path in attempt_root.iterdir() if path.is_dir())
    first_hashes = {
        path.name: sha256_file(path)
        for path in first.iterdir()
        if path.is_file()
    }
    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 2)
    states = iter([
        ({"next_generation": 0}, {}),
        ({"next_generation": 1}, {}),
    ])
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: next(states),
    )

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=lambda _command, **_kwargs: SimpleNamespace(returncode=0),
    )

    attempts = sorted(path for path in attempt_root.iterdir() if path.is_dir())
    assert len(attempts) == 2
    assert attempts[0] == first
    assert first_hashes == {
        path.name: sha256_file(path)
        for path in first.iterdir()
        if path.is_file()
    }
    resumed = json.loads((attempts[1] / "attempt.json").read_text("utf-8"))
    assert resumed["attempt_sequence"] == 2
    assert resumed["supervisor_attempt"] == 1


def test_worker_retry_budget_survives_new_supervisor(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    (run_root / "manifest.json").write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 1)
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: ({"next_generation": 0}, {}),
    )

    with pytest.raises(RuntimeError, match="gen0 failed 1 consecutive times"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=lambda _command, **_kwargs: SimpleNamespace(returncode=1),
        )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    before = {
        path.relative_to(attempt_root).as_posix(): sha256_file(path)
        for path in attempt_root.rglob("*")
        if path.is_file()
    }
    launches = []
    with pytest.raises(RuntimeError, match="retry budget already exhausted"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=lambda _command, **_kwargs: launches.append(True),
        )

    assert launches == []
    assert before == {
        path.relative_to(attempt_root).as_posix(): sha256_file(path)
        for path in attempt_root.rglob("*")
        if path.is_file()
    }


def test_worker_timeout_budget_survives_new_supervisor(monkeypatch, tmp_path):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )

    def load_state(_path, **_kwargs):
        manifest = json.loads(manifest_path.read_text("utf-8"))
        return {"next_generation": manifest["next_generation"]}, manifest

    monkeypatch.setattr(resilient_training, "_load_state", load_state)
    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 1)

    def timeout_once(command, **_kwargs):
        error = resilient_training.subprocess.TimeoutExpired(command, 300)
        error.pid = 7654
        raise error

    with pytest.raises(RuntimeError, match="timed out 1 consecutive times"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=timeout_once,
        )

    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 2)
    resumed_timeouts = []

    def commit_on_resume(_command, **kwargs):
        resumed_timeouts.append(kwargs["timeout"])
        manifest_path.write_text(
            '{"next_generation": 1}\n',
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=0, stdout="", stderr="", pid=7655)

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=commit_on_resume,
    )

    assert resumed_timeouts == [
        resilient_training.GENERATION_RETRY_TIMEOUT_SECONDS,
    ]


def test_worker_attempt_start_residue_is_preserved_and_sequence_advances(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    (run_root / "manifest.json").write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    residue = attempt_root / "attempt-000001-forensic"
    residue.mkdir(parents=True)
    start_path = residue / "attempt-start.json"
    start_path.write_text('{"status":"running"}\n', encoding="utf-8")
    start_hash = sha256_file(start_path)
    states = iter([
        ({"next_generation": 0}, {}),
        ({"next_generation": 1}, {}),
    ])
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: next(states),
    )

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=lambda _command, **_kwargs: SimpleNamespace(returncode=0),
    )

    assert sha256_file(start_path) == start_hash
    attempts = sorted(path for path in attempt_root.iterdir() if path.is_dir())
    assert len(attempts) == 2
    payload = json.loads((attempts[1] / "attempt.json").read_text("utf-8"))
    assert payload["attempt_sequence"] == 2


def test_worker_launch_residue_consumes_persisted_retry_budget(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    attempt = resilient_training._begin_worker_attempt(
        run_root=run_root,
        generation=0,
        attempt_sequence=1,
        supervisor_attempt=1,
        timeout_seconds=300,
        started_at_utc="2026-08-11T00:00:00+00:00",
        manifest_sha256_before=sha256_file(manifest_path),
        command=[sys.executable, "worker"],
    )
    resilient_training._record_worker_spawn(
        attempt_files=attempt,
        pid=4321,
        generation=0,
        attempt_sequence=1,
        supervisor_attempt=1,
    )
    resilient_training._record_worker_launch(
        attempt_files=attempt,
        pid=4321,
        generation=0,
        attempt_sequence=1,
        supervisor_attempt=1,
    )
    before = {
        path.name: sha256_file(path)
        for path in attempt.directory.iterdir()
        if path.is_file()
    }
    monkeypatch.setattr(resilient_training, "MAX_GENERATION_RETRIES", 1)
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: ({"next_generation": 0}, {}),
    )
    launches = []

    with pytest.raises(RuntimeError, match="retry budget already exhausted"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=lambda _command, **_kwargs: launches.append(True),
        )

    assert launches == []
    assert not (attempt.directory / "attempt.json").exists()
    assert before == {
        path.name: sha256_file(path)
        for path in attempt.directory.iterdir()
        if path.is_file()
    }


def test_post_commit_evidence_failure_does_not_roll_back_manifest(
        monkeypatch,
        tmp_path,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    committed = {"next_generation": 0}
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: (committed.copy(), {}),
    )

    def launch(_command, **_kwargs):
        committed["next_generation"] = 1
        manifest_path.write_text(
            '{"next_generation": 1}\n',
            encoding="utf-8",
        )
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(
        resilient_training,
        "_record_worker_attempt",
        lambda **_kwargs: (_ for _ in ()).throw(OSError("journal unavailable")),
    )
    with pytest.raises(OSError, match="journal unavailable"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=launch,
        )

    assert json.loads(manifest_path.read_text("utf-8"))["next_generation"] == 1
    launches = []
    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=lambda _command, **_kwargs: launches.append(True),
    )
    assert launches == []


@pytest.mark.parametrize(
    ("started", "expected_status"),
    [(False, "launch_error"), (True, "capture_error")],
)
def test_worker_launch_and_capture_errors_are_finalized(
        monkeypatch,
        tmp_path,
        started,
        expected_status,
        ):
    import src.resilient_training as resilient_training

    run_root = tmp_path / "run"
    run_root.mkdir()
    state_path = run_root / "training_state.pkl"
    manifest_path = run_root / "manifest.json"
    manifest_path.write_text(
        '{"next_generation": 0}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(
        resilient_training,
        "_load_state",
        lambda _path, **_kwargs: ({"next_generation": 0}, {}),
    )

    def launch(_command, **kwargs):
        if started:
            kwargs["on_spawned"](7654)
            kwargs["on_started"](7654)
        raise OSError("synthetic launcher failure")

    with pytest.raises(OSError, match="synthetic launcher failure"):
        resilient_training._run_worker_loop(
            state_path=state_path,
            generations=1,
            launch=launch,
        )

    attempt_root = run_root / "metadata" / "training-attempts" / "gen000000"
    attempt = next(path for path in attempt_root.iterdir() if path.is_dir())
    payload = json.loads((attempt / "attempt.json").read_text("utf-8"))
    assert payload["process_status"] == expected_status
    assert payload["commit_verified"] is False
    assert payload["supervisor_error_type"] == "OSError"
    assert payload["supervisor_error_message"] == "synthetic launcher failure"
    assert payload["launcher_pid"] == (7654 if started else None)


def test_windows_crash_suppression_disables_wer_ui(monkeypatch):
    import src.resilient_training as resilient_training

    calls = []

    class Function:
        def __init__(self, name, result=0):
            self.name = name
            self.result = result
            self.argtypes = None
            self.restype = None

        def __call__(self, *args):
            calls.append((self.name, args))
            return self.result

    kernel32 = SimpleNamespace(
        GetErrorMode=Function("GetErrorMode", 0x0004),
        SetErrorMode=Function("SetErrorMode"),
        SetThreadErrorMode=Function("SetThreadErrorMode", True),
        WerSetFlags=Function("WerSetFlags"),
    )
    monkeypatch.setattr(ctypes, "WinDLL", lambda *_args, **_kwargs: kernel32)

    resilient_training.suppress_windows_crash_dialogs()

    assert ("SetErrorMode", (0x0004 | 0x0001 | 0x0002 | 0x8000,)) in calls
    assert any(
        name == "SetThreadErrorMode"
        and args[0] == 0x0004 | 0x0001 | 0x0002 | 0x8000
        for name, args in calls
    )
    assert ("WerSetFlags", (0x0020,)) in calls


def test_project_package_startup_suppresses_native_crash_dialogs():
    import os
    import subprocess
    import sys

    from src.project_paths import PROJECT_ROOT

    if os.name != "nt":
        pytest.skip("Windows error mode is only available on Windows")
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import ctypes; "
                "import src; "
                "kernel32=ctypes.WinDLL('kernel32'); "
                "kernel32.GetErrorMode.restype=ctypes.c_uint; "
                "print(kernel32.GetErrorMode()); "
                "print(src.__file__)"
            ),
        ],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

    mode_text, startup_hook = completed.stdout.splitlines()
    mode = int(mode_text)
    assert mode & (0x0001 | 0x0002 | 0x8000) == 0x0001 | 0x0002 | 0x8000
    assert Path(startup_hook).resolve() == PROJECT_ROOT / "src" / "__init__.py"
