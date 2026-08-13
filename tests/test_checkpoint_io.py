"""Direct tests for transactional checkpoint persistence and compatibility."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from config.game_config import NEAT_CONFIG_PATH


class _PickleSideEffect:
    def __init__(self):
        self.calls = 0

    def __getstate__(self):
        self.calls += 1
        return {"calls": self.calls}


def test_neat_config_path_is_absolute_and_exists():
    assert Path(NEAT_CONFIG_PATH).is_absolute()
    assert Path(NEAT_CONFIG_PATH).is_file()


def test_atomic_json_replaces_complete_document(tmp_path):
    from src.checkpoint_io import atomic_json_dump

    path = tmp_path / "manifest.json"
    atomic_json_dump({"generation": 1}, path)
    atomic_json_dump({"generation": 2, "complete": True}, path)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "generation": 2,
        "complete": True,
    }
    assert not list(tmp_path.glob("*.tmp"))


def test_state_mirror_reuses_the_committed_pickle_bytes(tmp_path):
    from src.checkpoint_io import commit_snapshot

    state_path = tmp_path / "training_state.pkl"
    side_effect = _PickleSideEffect()
    manifest = commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=_metadata(),
        generation=-1,
        next_generation=0,
        state={"next_generation": 0, "side_effect": side_effect},
        mazes=["maze"],
    )
    committed_state = tmp_path / manifest["current"]["files"]["state"]["path"]

    assert side_effect.calls == 1
    assert state_path.read_bytes() == committed_state.read_bytes()


def test_checksum_mismatch_is_rejected(tmp_path):
    from src.checkpoint_io import (
        CheckpointIntegrityError,
        commit_snapshot,
        load_committed_state,
    )

    state_path = tmp_path / "training_state.pkl"
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=_metadata(),
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["maze"],
    )
    manifest = json.loads((tmp_path / "manifest.json").read_text("utf-8"))
    state_entry = manifest["current"]["files"]["state"]
    (tmp_path / state_entry["path"]).write_bytes(b"corrupt")

    with pytest.raises(CheckpointIntegrityError, match="checksum"):
        load_committed_state(state_path)


def test_incompatible_sensor_version_is_rejected(tmp_path):
    from src.checkpoint_io import (
        CheckpointCompatibilityError,
        commit_snapshot,
        load_committed_state,
    )

    state_path = tmp_path / "training_state.pkl"
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=_metadata(),
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["maze"],
    )

    with pytest.raises(CheckpointCompatibilityError, match="sensor"):
        load_committed_state(state_path, expected_sensor_version="other")


def test_failed_manifest_commit_recovers_previous_complete_generation(
        tmp_path, monkeypatch):
    import src.checkpoint_io as checkpoint_io

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    checkpoint_io.commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    original_atomic_json_dump = checkpoint_io.atomic_json_dump

    def fail_root_manifest(value, path):
        if Path(path) == tmp_path / "manifest.json":
            raise OSError("simulated crash before commit point")
        return original_atomic_json_dump(value, path)

    monkeypatch.setattr(checkpoint_io, "atomic_json_dump", fail_root_manifest)
    with pytest.raises(OSError, match="simulated crash"):
        checkpoint_io.commit_snapshot(
            run_root=tmp_path,
            state_path=state_path,
            metadata=metadata,
            generation=0,
            next_generation=1,
            state={"next_generation": 1},
            mazes=["gen0"],
            chaser="chaser0",
            runner="runner0",
        )

    state, manifest = checkpoint_io.load_committed_state(state_path)
    assert state["next_generation"] == 0
    assert manifest["generation"] == -1


def test_partial_champion_write_is_never_committed(tmp_path, monkeypatch):
    import src.checkpoint_io as checkpoint_io

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    checkpoint_io.commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    original_dump = checkpoint_io.atomic_pickle_dump

    def fail_final(value, path):
        if Path(path).name == "chaser_final.pkl":
            raise OSError("simulated champion interruption")
        return original_dump(value, path)

    monkeypatch.setattr(checkpoint_io, "atomic_pickle_dump", fail_final)
    with pytest.raises(OSError, match="champion interruption"):
        checkpoint_io.commit_snapshot(
            run_root=tmp_path,
            state_path=state_path,
            metadata=metadata,
            generation=0,
            next_generation=1,
            state={"next_generation": 1},
            mazes=["gen0"],
            chaser="chaser0",
            runner="runner0",
        )

    assert tuple(checkpoint_io.committed_generations(tmp_path)) == ()
    state, manifest = checkpoint_io.load_committed_state(state_path)
    assert state["next_generation"] == 0
    assert manifest["generation"] == -1


def test_completed_generation_commits_navigation_anchors_as_verified_files(
        tmp_path):
    from src.checkpoint_io import commit_snapshot, load_generation

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=0,
        next_generation=1,
        state={
            "next_generation": 1,
            "navigation_anchors": {
                "chaser": "anchor-chaser",
                "runner": "anchor-runner",
            },
        },
        mazes=["gen0"],
        chaser="champion-chaser",
        runner="champion-runner",
    )

    values, manifest = load_generation(tmp_path, 0)

    assert values["chaser_navigation_anchor"] == "anchor-chaser"
    assert values["runner_navigation_anchor"] == "anchor-runner"
    assert len(manifest["files"]["chaser_navigation_anchor"]["sha256"]) == 64
    assert len(manifest["files"]["runner_navigation_anchor"]["sha256"]) == 64


def test_completed_generation_commits_route_runner_as_verified_file(tmp_path):
    from src.checkpoint_io import commit_snapshot, load_generation

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=0,
        next_generation=1,
        state={"next_generation": 1},
        mazes=["gen0"],
        chaser="champion-chaser",
        runner="champion-runner",
        runner_route_champion="route-runner",
        runner_balanced_route_champion="balanced-route-runner",
    )

    values, manifest = load_generation(tmp_path, 0)

    assert values["runner_route_champion"] == "route-runner"
    assert values["runner_balanced_route_champion"] == "balanced-route-runner"
    assert values["runner_final"] == "champion-runner"
    assert values["runner_final"] != values["runner_route_champion"]
    assert len(manifest["files"]["runner_route_champion"]["sha256"]) == 64
    assert len(
        manifest["files"]["runner_balanced_route_champion"]["sha256"]
    ) == 64


def test_completed_generation_commits_self_runner_as_verified_file(tmp_path):
    from src.checkpoint_io import commit_snapshot, load_generation

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=0,
        next_generation=1,
        state={"next_generation": 1},
        mazes=["gen0"],
        chaser="champion-chaser",
        runner="champion-runner",
        runner_self_champion="self-runner",
    )

    values, manifest = load_generation(tmp_path, 0)

    assert values["runner_self_champion"] == "self-runner"
    assert values["runner_final"] == "champion-runner"
    assert values["runner_final"] != values["runner_self_champion"]
    assert len(manifest["files"]["runner_self_champion"]["sha256"]) == 64


def test_old_generation_without_self_runner_remains_loadable(tmp_path):
    from src.checkpoint_io import (
        available_selection_variants,
        commit_snapshot,
        load_generation,
    )

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=0,
        next_generation=1,
        state={
            "next_generation": 1,
            "navigation_anchors": {"chaser": "anchor-chaser"},
        },
        mazes=["gen0"],
        chaser="champion-chaser",
        runner="champion-runner",
    )

    values, manifest = load_generation(tmp_path, 0)

    assert "runner_self_champion" not in values
    assert "runner_self_champion" not in manifest["files"]
    assert available_selection_variants(values, manifest) == (
        "champion-pair",
        "navigation-anchor-chaser",
    )


def test_route_runner_write_failure_does_not_commit_generation(
        tmp_path, monkeypatch):
    import src.checkpoint_io as checkpoint_io

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    checkpoint_io.commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    original_dump = checkpoint_io.atomic_pickle_dump

    def fail_route(value, path):
        if Path(path).name == "runner_route_gen0.pkl":
            raise OSError("simulated route specialist interruption")
        return original_dump(value, path)

    monkeypatch.setattr(checkpoint_io, "atomic_pickle_dump", fail_route)
    with pytest.raises(OSError, match="route specialist interruption"):
        checkpoint_io.commit_snapshot(
            run_root=tmp_path,
            state_path=state_path,
            metadata=metadata,
            generation=0,
            next_generation=1,
            state={"next_generation": 1},
            mazes=["gen0"],
            chaser="chaser0",
            runner="runner0",
            runner_route_champion="route0",
        )

    assert tuple(checkpoint_io.committed_generations(tmp_path)) == ()
    state, manifest = checkpoint_io.load_committed_state(state_path)
    assert state["next_generation"] == 0
    assert manifest["generation"] == -1


def test_self_runner_write_failure_does_not_commit_generation(
        tmp_path, monkeypatch):
    import src.checkpoint_io as checkpoint_io

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    checkpoint_io.commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    original_dump = checkpoint_io.atomic_pickle_dump

    def fail_self(value, path):
        if Path(path).name == "runner_self_gen0.pkl":
            raise OSError("simulated self specialist interruption")
        return original_dump(value, path)

    monkeypatch.setattr(checkpoint_io, "atomic_pickle_dump", fail_self)
    with pytest.raises(OSError, match="self specialist interruption"):
        checkpoint_io.commit_snapshot(
            run_root=tmp_path,
            state_path=state_path,
            metadata=metadata,
            generation=0,
            next_generation=1,
            state={"next_generation": 1},
            mazes=["gen0"],
            chaser="chaser0",
            runner="runner0",
            runner_self_champion="self0",
        )

    assert tuple(checkpoint_io.committed_generations(tmp_path)) == ()
    state, manifest = checkpoint_io.load_committed_state(state_path)
    assert state["next_generation"] == 0
    assert manifest["generation"] == -1


def test_balanced_route_runner_write_failure_does_not_commit_generation(
        tmp_path, monkeypatch):
    import src.checkpoint_io as checkpoint_io

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    checkpoint_io.commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    original_dump = checkpoint_io.atomic_pickle_dump

    def fail_balanced(value, path):
        if Path(path).name == "runner_balanced_route_gen0.pkl":
            raise OSError("simulated balanced specialist interruption")
        return original_dump(value, path)

    monkeypatch.setattr(checkpoint_io, "atomic_pickle_dump", fail_balanced)
    with pytest.raises(OSError, match="balanced specialist interruption"):
        checkpoint_io.commit_snapshot(
            run_root=tmp_path,
            state_path=state_path,
            metadata=metadata,
            generation=0,
            next_generation=1,
            state={"next_generation": 1},
            mazes=["gen0"],
            chaser="chaser0",
            runner="runner0",
            runner_route_champion="route0",
            runner_balanced_route_champion="balanced0",
        )

    assert tuple(checkpoint_io.committed_generations(tmp_path)) == ()
    state, manifest = checkpoint_io.load_committed_state(state_path)
    assert state["next_generation"] == 0
    assert manifest["generation"] == -1


def test_selected_anchor_variant_loads_only_the_declared_same_generation_pair(
        tmp_path):
    from src.checkpoint_io import (
        CheckpointIntegrityError,
        atomic_json_dump,
        commit_snapshot,
        load_generation,
        load_run_checkpoints,
    )

    state_path = tmp_path / "training_state.pkl"
    metadata = _metadata()
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["initial"],
    )
    commit_snapshot(
        run_root=tmp_path,
        state_path=state_path,
        metadata=metadata,
        generation=0,
        next_generation=1,
        state={
            "next_generation": 1,
            "navigation_anchors": {
                "chaser": "anchor-chaser",
                "runner": "anchor-runner",
            },
        },
        mazes=["gen0"],
        chaser="champion-chaser",
        runner="champion-runner",
    )
    _values, manifest = load_generation(tmp_path, 0)
    selection_path = tmp_path / "metadata" / "selection.json"
    selection = {
        "schema_version": 2,
        "generation": 0,
        "candidate_variant": "navigation-anchor-chaser",
        "chaser_source": "chaser_navigation_anchor",
        "runner_source": "runner_champion",
        "chaser_sha256": manifest["files"][
            "chaser_navigation_anchor"
        ]["sha256"],
        "runner_sha256": manifest["files"]["runner_champion"]["sha256"],
    }
    atomic_json_dump(selection, selection_path)

    mazes, chaser, runner, _loaded_manifest = load_run_checkpoints(tmp_path)

    assert mazes == ["gen0"]
    assert chaser == "anchor-chaser"
    assert runner == "champion-runner"

    from src.performance_eval import bundle_from_run

    bundle = bundle_from_run(tmp_path)
    assert bundle.chaser == "anchor-chaser"
    assert bundle.runner == "champion-runner"

    selection["chaser_sha256"] = "forged"
    atomic_json_dump(selection, selection_path)
    with pytest.raises(CheckpointIntegrityError, match="selection checksums"):
        load_run_checkpoints(tmp_path)


def _metadata() -> dict:
    return {
        "state_version": 6,
        "run_id": "test-run",
        "seed": 7,
        "neat_version": "2.0.0",
        "config_sha256": "config-hash",
        "sensor_version": "runner-escape-v2",
    }


def test_behavior_config_hash_covers_navigation_rewards_and_versions():
    from src.behavior_config import behavior_config_payload, behavior_config_sha256

    payload = behavior_config_payload(
        state_version=9,
        manifest_version=1,
    )
    digest = behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )

    assert payload["versions"] == {
        "manifest": 1,
        "maze": "comfortable-routes-v2",
        "navigation_guard": "complete-cycle-telemetry-v9",
        "sensor": "projected-threat-suppression-policy-v27",
        "state": 9,
    }
    assert payload["speeds"] == {
        "chaser": 5.0,
        "legacy_runner": 4.0,
        "runner": 4.25,
    }
    assert payload["initialization"] == {
        "navigation_seed_genomes": 10,
        "version": "mixed-momentum-tactical-prior-v8",
    }
    assert payload["navigation"]["recovery_max_frames"] == 20
    assert "waypoint_reverse_window_frames" not in payload["navigation"]
    assert "waypoint_reverse_trigger_count" not in payload["navigation"]
    assert payload["navigation"]["runner_tactical_radius"] == 8
    assert payload["navigation"]["runner_target_switch_margin"] == 3
    assert payload["navigation"]["runner_boundary_safety_margin"] == 2
    assert payload["navigation"]["runner_projected_threat_route_threshold"] == 80
    assert payload["navigation"]["chaser_parallel_streak_frames"] == 30
    assert payload["navigation"]["chaser_parallel_min_vertical_cells"] == 1
    assert payload["navigation"]["chaser_parallel_boundary_cells"] == 1
    assert payload["navigation"]["chaser_parallel_max_horizontal_cells"] == 2
    assert payload["navigation"]["chaser_target_commit_frames"] == 60
    assert payload["navigation"]["chaser_target_cooldown_frames"] == 30
    assert payload["rewards"]["recovery_penalty"] == 20.0
    assert payload["rewards"]["chaser_stagnation_penalty"] == 0.5
    assert payload["training"]["hall_of_fame_eval_mazes"] == 2
    assert payload["training"]["hall_of_fame_size"] == 8
    assert payload["training"]["hall_of_fame_storage_policy"] == (
        "fitness-neutral-allocation-light-phenotype-v1"
    )
    assert payload["training"]["runner_hall_of_fame_match_policy"] == (
        "single-historical-chaser-two-mazes-v1"
    )
    assert payload["training"]["runner_hall_of_fame_maze_policy"] == (
        "rotating-complementary-training-topologies-v1"
    )
    assert payload["training"]["script_baseline_eval_mazes"] == 1
    assert payload["training"]["chaser_seeded_random_eval_mazes"] == 3
    assert payload["training"]["runner_adversarial_frame_limit"] == 900
    assert payload["training"]["num_mazes"] == 3
    assert payload["training"]["runner_route_greedy_eval_mazes"] == 3
    assert payload["training"]["runner_route_greedy_frame_limit"] == 900
    assert payload["selection"]["candidate_protocol_version"] == 5
    assert payload["selection"]["runner_self_champion_policy"] == (
        "clean-complete-adversarial-survival-hof-score-v1"
    )
    assert payload["selection"]["runner_route_champion_policy"] == (
        "clean-survival-normalized-score-v1"
    )
    assert payload["selection"]["runner_balanced_route_champion_policy"] == (
        "clean-exact-one-of-three-fitness-score-v1"
    )
    assert "clean_navigation_reward" not in payload["rewards"]
    assert len(digest) == 64


def test_behavior_config_hash_changes_with_runner_adversarial_horizon(
        monkeypatch):
    import src.behavior_config as behavior_config

    original = behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )
    monkeypatch.setattr(
        behavior_config, "RUNNER_ADVERSARIAL_FRAME_LIMIT", 901,
    )

    assert behavior_config.behavior_config_payload(
        state_version=9,
        manifest_version=1,
    )["training"]["runner_adversarial_frame_limit"] == 901
    assert behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    ) != original


def test_behavior_config_hash_changes_with_training_maze_count(monkeypatch):
    import src.behavior_config as behavior_config

    original = behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )
    monkeypatch.setattr(behavior_config, "NUM_MAZES", 4)

    assert behavior_config.behavior_config_payload(
        state_version=9,
        manifest_version=1,
    )["training"]["num_mazes"] == 4
    assert behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    ) != original


def test_behavior_config_hash_changes_with_self_champion_policy(monkeypatch):
    import src.behavior_config as behavior_config

    original = behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )
    monkeypatch.setattr(
        behavior_config,
        "RUNNER_SELF_CHAMPION_POLICY",
        "different-self-champion-policy",
    )

    assert behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    ) != original


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("HALL_OF_FAME_SIZE", 9),
        ("HALL_OF_FAME_STORAGE_POLICY", "different-policy"),
        ("RUNNER_HALL_OF_FAME_MATCH_POLICY", "different-match-policy"),
        ("RUNNER_HALL_OF_FAME_MAZE_POLICY", "different-maze-policy"),
    ],
)
def test_behavior_config_hash_changes_with_hall_of_fame_storage(
        monkeypatch, name, value,
        ):
    import src.behavior_config as behavior_config

    original = behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )
    monkeypatch.setattr(behavior_config, name, value)

    assert behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    ) != original


def test_behavior_config_hash_changes_with_projected_threat_threshold(
        monkeypatch):
    import src.behavior_config as behavior_config

    original = behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )
    monkeypatch.setattr(
        behavior_config, "RUNNER_PROJECTED_THREAT_ROUTE_THRESHOLD", 81,
    )

    assert behavior_config.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    ) != original


def test_v9_manifest_round_trips_maze_and_behavior_identity(tmp_path):
    from src.behavior_config import behavior_config_sha256
    from src.checkpoint_io import MANIFEST_VERSION, commit_snapshot, load_run_manifest
    from src.maze import MAZE_VERSION
    from src.sensors import CURRENT_SENSOR_VERSION

    behavior_hash = behavior_config_sha256(
        state_version=9,
        manifest_version=MANIFEST_VERSION,
    )
    metadata = {
        **_metadata(),
        "state_version": 9,
        "sensor_version": CURRENT_SENSOR_VERSION,
        "maze_version": MAZE_VERSION,
        "behavior_config_sha256": behavior_hash,
    }
    commit_snapshot(
        run_root=tmp_path,
        state_path=tmp_path / "training_state.pkl",
        metadata=metadata,
        generation=-1,
        next_generation=0,
        state={"next_generation": 0},
        mazes=["maze"],
    )

    manifest = load_run_manifest(
        tmp_path,
        expected_maze_version=MAZE_VERSION,
        expected_behavior_config_sha256=behavior_hash,
    )
    assert manifest["maze_version"] == MAZE_VERSION
    assert manifest["behavior_config_sha256"] == behavior_hash

    root_manifest_path = tmp_path / "manifest.json"
    forged = json.loads(root_manifest_path.read_text(encoding="utf-8"))
    forged["behavior_config_sha256"] = "forged"
    root_manifest_path.write_text(json.dumps(forged), encoding="utf-8")
    from src.checkpoint_io import CheckpointIntegrityError

    with pytest.raises(CheckpointIntegrityError, match="metadata"):
        load_run_manifest(tmp_path)
