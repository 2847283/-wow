"""Direct tests for safe run creation, resume, locking, and worker recovery."""
from __future__ import annotations

from pathlib import Path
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
        state_version: int = 8,
        config_hash: str = "cfg",
        sensor_version: str = "runner-escape-wall-v3",
        ) -> Path:
    state_path = root / "training_state.pkl"
    metadata = {
        "state_version": state_version,
        "run_id": root.name,
        "seed": seed,
        "neat_version": "2.0.0",
        "config_sha256": config_hash,
        "sensor_version": sensor_version,
    }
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

    state_path = _committed_state(tmp_path / "run", state_version=7)
    with pytest.raises(CheckpointCompatibilityError, match="state version"):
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


def test_worker_timeout_retries_same_generation(monkeypatch, tmp_path):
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

    def launch(command, **_kwargs):
        launches.append(True)
        if len(launches) == 1:
            raise resilient_training.subprocess.TimeoutExpired(command, 300)
        return SimpleNamespace(returncode=0)

    resilient_training._run_worker_loop(
        state_path=state_path,
        generations=1,
        launch=launch,
    )

    assert len(launches) == 2
