"""Isolated run layouts, legacy preservation, and process-exclusive locks."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import threading
import uuid

from src.checkpoint_io import atomic_json_dump, sha256_file
from src.project_paths import RUNS_ROOT


RUN_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_PROCESS_LOCKS: set[Path] = set()
_PROCESS_LOCKS_GUARD = threading.Lock()


class TrainingLockedError(RuntimeError):
    """Another supervisor already owns the run's training lock."""


@dataclass(frozen=True)
class RunPaths:
    root: Path
    state_path: Path
    manifest_path: Path
    generations_dir: Path
    metadata_dir: Path
    lock_path: Path


def _validate_run_id(run_id: str) -> str:
    if not RUN_ID_PATTERN.fullmatch(run_id):
        raise ValueError(
            "run_id must use 1-80 ASCII letters, digits, dot, underscore, or dash"
        )
    return run_id


def generated_run_id() -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run-{timestamp}-{uuid.uuid4().hex[:8]}"


def _paths(root: Path, state_path: Path) -> RunPaths:
    return RunPaths(
        root=root,
        state_path=state_path,
        manifest_path=root / "manifest.json",
        generations_dir=root / "generations",
        metadata_dir=root / "metadata",
        lock_path=root / ".training.lock",
    )


def resolve_run_paths(
        *,
        runs_root: str | Path = RUNS_ROOT,
        fresh: bool,
        run_id: str | None = None,
        state_path: str | Path | None = None,
        ) -> RunPaths:
    """Resolve and, for fresh runs, reserve one isolated directory."""
    root_container = Path(runs_root).resolve()
    if state_path is not None:
        state = Path(state_path).resolve()
        root = state.parent
        resolved_run_id = _validate_run_id(run_id) if run_id else root.name
        _validate_run_id(resolved_run_id)
    elif run_id is not None:
        resolved_run_id = _validate_run_id(run_id)
        root = root_container / resolved_run_id
        state = root / "training_state.pkl"
    elif fresh:
        resolved_run_id = generated_run_id()
        root = root_container / resolved_run_id
        state = root / "training_state.pkl"
    else:
        latest_path = root_container / "latest.json"
        if not latest_path.is_file():
            raise FileNotFoundError(
                "no resumable run is selected; pass --run-id or use --fresh"
            )
        try:
            latest = json.loads(latest_path.read_text(encoding="utf-8"))
            resolved_run_id = _validate_run_id(latest["run_id"])
        except (OSError, UnicodeError, json.JSONDecodeError, KeyError,
                TypeError, ValueError) as error:
            raise RuntimeError("runs/latest.json is invalid") from error
        root = root_container / resolved_run_id
        state = root / latest.get("state_name", "training_state.pkl")

    paths = _paths(root.resolve(), state.resolve())
    if fresh:
        if paths.root.exists() and any(paths.root.iterdir()):
            raise FileExistsError(
                f"run directory already exists and will not be overwritten: {paths.root}"
            )
        paths.root.mkdir(parents=True, exist_ok=True)
        paths.generations_dir.mkdir(exist_ok=True)
        paths.metadata_dir.mkdir(exist_ok=True)
    else:
        if not paths.manifest_path.is_file():
            raise FileNotFoundError(
                f"run manifest does not exist: {paths.manifest_path}"
            )
    return paths


def mark_latest(paths: RunPaths, runs_root: str | Path = RUNS_ROOT) -> None:
    root_container = Path(runs_root).resolve()
    root_container.mkdir(parents=True, exist_ok=True)
    atomic_json_dump(
        {
            "run_id": paths.root.name,
            "state_name": paths.state_path.name,
        },
        root_container / "latest.json",
    )


class TrainingLock:
    """Non-blocking one-byte OS lock released automatically on process death."""

    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()
        self._handle = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _PROCESS_LOCKS_GUARD:
            if self.path in _PROCESS_LOCKS:
                raise TrainingLockedError(
                    f"training directory is already locked: {self.path.parent}"
                )
            _PROCESS_LOCKS.add(self.path)
        try:
            self._handle = self.path.open("a+b")
            self._handle.seek(0)
            if self._handle.read(1) == b"":
                self._handle.seek(0)
                self._handle.write(b"0")
                self._handle.flush()
            self._handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self._handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as error:
            if self._handle is not None:
                self._handle.close()
                self._handle = None
            with _PROCESS_LOCKS_GUARD:
                _PROCESS_LOCKS.discard(self.path)
            raise TrainingLockedError(
                f"training directory is already locked: {self.path.parent}"
            ) from error
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if self._handle is not None:
                self._handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(self._handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self._handle.fileno(), fcntl.LOCK_UN)
        finally:
            if self._handle is not None:
                self._handle.close()
                self._handle = None
            with _PROCESS_LOCKS_GUARD:
                _PROCESS_LOCKS.discard(self.path)
        return False


def migrate_legacy_checkpoints(
        legacy_dir: str | Path,
        runs_root: str | Path = RUNS_ROOT,
        ) -> Path:
    """Copy legacy artifacts and record hashes without touching their source."""
    source = Path(legacy_dir).resolve()
    if not source.is_dir() or not any(source.iterdir()):
        raise FileNotFoundError(f"legacy checkpoint directory is empty: {source}")
    migration_root = Path(runs_root).resolve() / "_legacy"
    destination = migration_root / (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-")
        + uuid.uuid4().hex[:8]
    )
    copied_root = destination / "checkpoints"
    copied_root.parent.mkdir(parents=True, exist_ok=False)
    shutil.copytree(source, copied_root)
    inventory = []
    for path in sorted(source.rglob("*")):
        if path.is_file():
            relative = path.relative_to(source)
            copied = copied_root / relative
            inventory.append({
                "path": relative.as_posix(),
                "size": path.stat().st_size,
                "sha256": sha256_file(path),
                "copied_sha256": sha256_file(copied),
            })
    atomic_json_dump(
        {
            "source": str(source),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "files": inventory,
        },
        destination / "migration.json",
    )
    return destination
