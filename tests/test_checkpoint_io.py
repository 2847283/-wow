"""Direct tests for transactional checkpoint persistence and compatibility."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from config.game_config import NEAT_CONFIG_PATH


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


def _metadata() -> dict:
    return {
        "state_version": 6,
        "run_id": "test-run",
        "seed": 7,
        "neat_version": "2.0.0",
        "config_sha256": "config-hash",
        "sensor_version": "runner-escape-v2",
    }
