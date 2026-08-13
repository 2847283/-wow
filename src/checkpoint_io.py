"""Transactional checkpoint persistence and verified loading.

The root ``manifest.json`` is the only commit point.  Generation directories
are immutable, so a crash can leave an unreferenced directory but can never
make a half-written generation current.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import pickle
import uuid
from typing import Any, Iterable

import neat

from config.game_config import NEAT_CONFIG_PATH
from src.project_paths import LEGACY_CHECKPOINTS


MANIFEST_VERSION = 1
CKPT = LEGACY_CHECKPOINTS

CHAMPION_PAIR_VARIANT = "champion-pair"
NAVIGATION_ANCHOR_CHASER_VARIANT = "navigation-anchor-chaser"
SELF_RUNNER_VARIANT = "self-runner"
NAVIGATION_ANCHOR_CHASER_SELF_RUNNER_VARIANT = (
    "navigation-anchor-chaser-self-runner"
)
ROUTE_RUNNER_VARIANT = "route-runner"
NAVIGATION_ANCHOR_CHASER_ROUTE_RUNNER_VARIANT = (
    "navigation-anchor-chaser-route-runner"
)
BALANCED_ROUTE_RUNNER_VARIANT = "balanced-route-runner"
NAVIGATION_ANCHOR_CHASER_BALANCED_ROUTE_RUNNER_VARIANT = (
    "navigation-anchor-chaser-balanced-route-runner"
)
SELECTION_CANDIDATE_PROTOCOL_VERSION = 5
RUNNER_SELF_CHAMPION_POLICY = (
    "clean-complete-adversarial-survival-hof-score-v1"
)
RUNNER_ROUTE_CHAMPION_POLICY = "clean-survival-normalized-score-v1"
RUNNER_BALANCED_ROUTE_CHAMPION_POLICY = (
    "clean-exact-one-of-three-fitness-score-v1"
)
SELECTION_PAIR_SOURCES = {
    CHAMPION_PAIR_VARIANT: ("chaser_champion", "runner_champion"),
    NAVIGATION_ANCHOR_CHASER_VARIANT: (
        "chaser_navigation_anchor",
        "runner_champion",
    ),
    SELF_RUNNER_VARIANT: (
        "chaser_champion",
        "runner_self_champion",
    ),
    NAVIGATION_ANCHOR_CHASER_SELF_RUNNER_VARIANT: (
        "chaser_navigation_anchor",
        "runner_self_champion",
    ),
    ROUTE_RUNNER_VARIANT: (
        "chaser_champion",
        "runner_route_champion",
    ),
    NAVIGATION_ANCHOR_CHASER_ROUTE_RUNNER_VARIANT: (
        "chaser_navigation_anchor",
        "runner_route_champion",
    ),
    BALANCED_ROUTE_RUNNER_VARIANT: (
        "chaser_champion",
        "runner_balanced_route_champion",
    ),
    NAVIGATION_ANCHOR_CHASER_BALANCED_ROUTE_RUNNER_VARIANT: (
        "chaser_navigation_anchor",
        "runner_balanced_route_champion",
    ),
}


class CheckpointError(RuntimeError):
    """Base class for checkpoint failures with an actionable message."""


class CheckpointIntegrityError(CheckpointError):
    """A file is missing, damaged, outside the run, or fails its checksum."""


class CheckpointCompatibilityError(CheckpointError):
    """A valid checkpoint belongs to incompatible training semantics."""


def available_selection_variants(
        values: dict,
        generation_manifest: dict,
        ) -> tuple[str, ...]:
    """Return the predeclared same-generation pairs with verified artifacts."""
    files = generation_manifest.get("files", {})
    return tuple(
        variant
        for variant, sources in SELECTION_PAIR_SOURCES.items()
        if all(source in values and source in files for source in sources)
    )


def resolve_generation_pair(
        values: dict,
        generation_manifest: dict,
        candidate_variant: str = CHAMPION_PAIR_VARIANT,
        ) -> tuple[Any, Any, str, str, str, str]:
    """Resolve one whitelisted pair and its source names/content hashes."""
    try:
        chaser_source, runner_source = SELECTION_PAIR_SOURCES[candidate_variant]
        chaser = values[chaser_source]
        runner = values[runner_source]
        chaser_sha256 = generation_manifest["files"][chaser_source]["sha256"]
        runner_sha256 = generation_manifest["files"][runner_source]["sha256"]
    except (KeyError, TypeError) as error:
        raise CheckpointIntegrityError(
            f"generation does not contain selection variant "
            f"{candidate_variant!r}"
        ) from error
    if not all(
            isinstance(value, str) and value
            for value in (chaser_sha256, runner_sha256)
            ):
        raise CheckpointIntegrityError("selection source checksum is invalid")
    return (
        chaser,
        runner,
        chaser_source,
        runner_source,
        chaser_sha256,
        runner_sha256,
    )


def fsync_directory(path: str | Path) -> None:
    """Best-effort directory fsync; Windows does not expose it consistently."""
    try:
        descriptor = os.open(str(Path(path)), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)


def atomic_write_bytes(payload: bytes, path: str | Path) -> None:
    """Write, fsync, and atomically replace one file in its destination dir."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(
        f".{destination.name}.{uuid.uuid4().hex}.tmp"
    )
    try:
        with temporary.open("wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
        fsync_directory(destination.parent)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def atomic_pickle_dump(value: Any, path: str | Path) -> None:
    atomic_write_bytes(
        pickle.dumps(value, protocol=pickle.HIGHEST_PROTOCOL),
        path,
    )


def atomic_json_dump(value: Any, path: str | Path) -> None:
    payload = (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    atomic_write_bytes(payload, path)


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _entry(path: Path, run_root: Path) -> dict[str, str]:
    return {
        "path": path.relative_to(run_root).as_posix(),
        "sha256": sha256_file(path),
    }


def _resolved_entry(run_root: Path, entry: dict) -> Path:
    try:
        candidate = (run_root / entry["path"]).resolve()
        candidate.relative_to(run_root.resolve())
    except (KeyError, TypeError, ValueError) as error:
        raise CheckpointIntegrityError("invalid checkpoint path entry") from error
    if not candidate.is_file():
        raise CheckpointIntegrityError(
            f"checkpoint file is missing: {entry.get('path')!r}"
        )
    actual = sha256_file(candidate)
    expected = entry.get("sha256")
    if actual != expected:
        raise CheckpointIntegrityError(
            f"checkpoint checksum mismatch for {entry.get('path')!r}: "
            f"expected {expected}, got {actual}"
        )
    return candidate


def _read_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise CheckpointIntegrityError(f"cannot read JSON checkpoint {path}") from error
    if not isinstance(value, dict):
        raise CheckpointIntegrityError(f"checkpoint JSON is not an object: {path}")
    return value


def _verified_pickle(run_root: Path, entry: dict) -> Any:
    path = _resolved_entry(run_root, entry)
    try:
        with path.open("rb") as handle:
            return pickle.load(handle)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError,
            ImportError, IndexError, TypeError, ValueError) as error:
        raise CheckpointIntegrityError(
            f"verified pickle cannot be decoded: {entry.get('path')!r}"
        ) from error


def _required_metadata(metadata: dict) -> dict:
    names = [
        "state_version",
        "run_id",
        "seed",
        "neat_version",
        "config_sha256",
        "sensor_version",
    ]
    if int(metadata.get("state_version", -1)) >= 9:
        names.extend(("maze_version", "behavior_config_sha256"))
    missing = [name for name in names if name not in metadata]
    if missing:
        raise ValueError(f"missing checkpoint metadata: {', '.join(missing)}")
    return {name: metadata[name] for name in names}


def commit_snapshot(
        *,
        run_root: str | Path,
        state_path: str | Path,
        metadata: dict,
        generation: int,
        next_generation: int,
        state: Any,
        mazes: Any,
        chaser: Any | None = None,
        runner: Any | None = None,
        runner_self_champion: Any | None = None,
        runner_route_champion: Any | None = None,
        runner_balanced_route_champion: Any | None = None,
        ) -> dict:
    """Atomically commit an initial or completed-generation snapshot.

    The state mirror is replaced before the root manifest.  Loaders ignore the
    mirror and follow the manifest's immutable state entry, so a crash between
    those writes still recovers the previous complete generation.
    """
    root = Path(run_root).resolve()
    mirror = Path(state_path).resolve()
    if mirror.parent != root:
        raise ValueError("state_path must be directly inside its isolated run directory")
    root.mkdir(parents=True, exist_ok=True)
    generations_dir = root / "generations"
    generations_dir.mkdir(exist_ok=True)
    manifest_path = root / "manifest.json"
    normalized_metadata = _required_metadata(metadata)

    previous = None
    if manifest_path.exists():
        previous = load_run_manifest(root)
        for name, value in normalized_metadata.items():
            if previous.get(name) != value:
                raise CheckpointCompatibilityError(
                    f"cannot commit with changed {name}: "
                    f"{previous.get(name)!r} != {value!r}"
                )
        if generation < 0:
            raise CheckpointCompatibilityError("initial state is already committed")
        if previous["next_generation"] != generation:
            raise CheckpointCompatibilityError(
                f"generation commit is out of order: expected "
                f"{previous['next_generation']}, got {generation}"
            )
    elif generation != -1 or next_generation != 0:
        raise CheckpointCompatibilityError("the first commit must be initial generation -1")

    if generation >= 0 and (chaser is None or runner is None):
        raise ValueError("completed generations require both role champions")

    token = uuid.uuid4().hex
    label = "initial" if generation < 0 else f"{generation:06d}"
    staging = generations_dir / f".{label}.{token}.tmp"
    committed_dir = generations_dir / f"{label}-{token[:12]}"
    staging.mkdir()
    try:
        values: dict[str, tuple[str, Any]] = {
            "state": ("state.pkl", state),
            "mazes": ("mazes.pkl", mazes),
        }
        if generation >= 0:
            values.update({
                "chaser_champion": (f"chaser_gen{generation}.pkl", chaser),
                "runner_champion": (f"runner_gen{generation}.pkl", runner),
                "chaser_final": ("chaser_final.pkl", chaser),
                "runner_final": ("runner_final.pkl", runner),
            })
            if runner_self_champion is not None:
                values["runner_self_champion"] = (
                    f"runner_self_gen{generation}.pkl",
                    runner_self_champion,
                )
            if runner_route_champion is not None:
                values["runner_route_champion"] = (
                    f"runner_route_gen{generation}.pkl",
                    runner_route_champion,
                )
            if runner_balanced_route_champion is not None:
                values["runner_balanced_route_champion"] = (
                    f"runner_balanced_route_gen{generation}.pkl",
                    runner_balanced_route_champion,
                )
            anchors = (
                state.get("navigation_anchors")
                if isinstance(state, dict)
                else None
            )
            if isinstance(anchors, dict):
                if "chaser" in anchors:
                    values["chaser_navigation_anchor"] = (
                        "chaser_navigation_anchor.pkl",
                        anchors["chaser"],
                    )
                if "runner" in anchors:
                    values["runner_navigation_anchor"] = (
                        "runner_navigation_anchor.pkl",
                        anchors["runner"],
                    )
        for filename, value in values.values():
            atomic_pickle_dump(value, staging / filename)

        final_files = {
            logical: _entry(staging / filename, staging)
            for logical, (filename, _value) in values.items()
        }
        generation_manifest = {
            "manifest_version": MANIFEST_VERSION,
            **normalized_metadata,
            "generation": generation,
            "next_generation": next_generation,
            "files": final_files,
        }
        atomic_json_dump(generation_manifest, staging / "generation_manifest.json")
        fsync_directory(staging)
        os.replace(staging, committed_dir)
        fsync_directory(generations_dir)
    finally:
        # A staging directory with files is forensic evidence.  Do not delete
        # it here; successful replacement makes this path disappear.
        pass

    relative_prefix = committed_dir.relative_to(root).as_posix()
    committed_files = {
        logical: {
            "path": f"{relative_prefix}/{entry['path']}",
            "sha256": entry["sha256"],
        }
        for logical, entry in final_files.items()
    }
    generation_manifest_entry = _entry(
        committed_dir / "generation_manifest.json", root,
    )
    current = {
        "generation_manifest": generation_manifest_entry,
        "files": committed_files,
    }
    generations = dict(previous.get("generations", {})) if previous else {}
    if generation >= 0:
        generations[str(generation)] = generation_manifest_entry
    root_manifest = {
        "manifest_version": MANIFEST_VERSION,
        **normalized_metadata,
        "generation": generation,
        "next_generation": next_generation,
        "current": current,
        "generations": generations,
    }

    # Mirror the exact immutable state bytes.  Some third-party objects mutate
    # their internal indexers from ``__getstate__``; serializing the same state
    # object twice would therefore make the convenience mirror diverge from
    # the manifest-verified recovery state.
    committed_state_path = committed_dir / final_files["state"]["path"]
    atomic_write_bytes(committed_state_path.read_bytes(), mirror)
    atomic_json_dump(root_manifest, manifest_path)
    return root_manifest


def load_run_manifest(
        run_root: str | Path,
        *,
        expected_state_version: int | None = None,
        expected_run_id: str | None = None,
        expected_seed: int | None = None,
        expected_neat_version: str | None = None,
        expected_config_sha256: str | None = None,
        expected_sensor_version: str | None = None,
        expected_maze_version: str | None = None,
        expected_behavior_config_sha256: str | None = None,
        ) -> dict:
    root = Path(run_root).resolve()
    manifest = _read_json(root / "manifest.json")
    if manifest.get("manifest_version") != MANIFEST_VERSION:
        raise CheckpointCompatibilityError(
            f"manifest version {manifest.get('manifest_version')!r} is not supported"
        )
    expectations = {
        "state_version": expected_state_version,
        "run_id": expected_run_id,
        "seed": expected_seed,
        "neat_version": expected_neat_version,
        "config_sha256": expected_config_sha256,
        "sensor_version": expected_sensor_version,
        "maze_version": expected_maze_version,
        "behavior_config_sha256": expected_behavior_config_sha256,
    }
    for name, expected in expectations.items():
        if expected is not None and manifest.get(name) != expected:
            raise CheckpointCompatibilityError(
                f"{name.replace('_', ' ')} mismatch: expected {expected!r}, "
                f"got {manifest.get(name)!r}"
            )

    try:
        current = manifest["current"]
        generation_manifest_path = _resolved_entry(
            root, current["generation_manifest"],
        )
        generation_manifest = _read_json(generation_manifest_path)
        files = current["files"]
    except KeyError as error:
        raise CheckpointIntegrityError("manifest is missing current files") from error
    if generation_manifest.get("generation") != manifest.get("generation"):
        raise CheckpointIntegrityError("root and generation manifests disagree")
    try:
        if _required_metadata(generation_manifest) != _required_metadata(manifest):
            raise CheckpointIntegrityError(
                "root and generation manifest metadata disagree"
            )
    except ValueError as error:
        raise CheckpointIntegrityError(
            "root or generation manifest metadata is incomplete"
        ) from error
    if generation_manifest.get("files") != {
            logical: {
                "path": Path(entry["path"]).name,
                "sha256": entry["sha256"],
            }
            for logical, entry in files.items()
            }:
        raise CheckpointIntegrityError("root and generation file manifests disagree")
    for entry in files.values():
        _resolved_entry(root, entry)
    return manifest


def load_committed_state(
        state_path: str | Path,
        **expectations,
        ) -> tuple[Any, dict]:
    mirror = Path(state_path).resolve()
    manifest = load_run_manifest(mirror.parent, **expectations)
    state = _verified_pickle(
        mirror.parent,
        manifest["current"]["files"]["state"],
    )
    if not isinstance(state, dict):
        raise CheckpointIntegrityError("training state pickle is not a dictionary")
    if state.get("next_generation") != manifest.get("next_generation"):
        raise CheckpointIntegrityError("state and manifest next_generation disagree")
    return state, manifest


def load_generation(run_root: str | Path, generation: int) -> tuple[dict, dict]:
    root = Path(run_root).resolve()
    manifest = load_run_manifest(root)
    try:
        generation_entry = manifest["generations"][str(generation)]
    except KeyError as error:
        raise FileNotFoundError(f"generation {generation} is not committed") from error
    generation_path = _resolved_entry(root, generation_entry)
    generation_manifest = _read_json(generation_path)
    if generation_manifest.get("generation") != generation:
        raise CheckpointIntegrityError("generation number mismatch")
    directory = generation_path.parent
    values = {}
    for logical, entry in generation_manifest.get("files", {}).items():
        rooted_entry = {
            "path": (directory / entry["path"]).relative_to(root).as_posix(),
            "sha256": entry["sha256"],
        }
        values[logical] = _verified_pickle(root, rooted_entry)
    return values, generation_manifest


def committed_generations(run_root: str | Path) -> Iterable[int]:
    manifest = load_run_manifest(run_root)
    return tuple(sorted(int(value) for value in manifest.get("generations", {})))


def load_neat_config() -> neat.Config:
    return neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        str(NEAT_CONFIG_PATH),
    )


def _load_unverified_legacy_pickle(path: Path) -> Any:
    """Load user-owned legacy data; callers should preserve hashes first."""
    try:
        with path.open("rb") as handle:
            return pickle.load(handle)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError,
            ImportError, IndexError, TypeError, ValueError) as error:
        raise CheckpointIntegrityError(f"legacy pickle is corrupt: {path}") from error


def load_checkpoints(
        use_best: bool = False,
        ckpt_dir: str | Path = CKPT,
        ) -> tuple:
    """Backward-compatible legacy loader used until a run manifest is chosen."""
    directory = Path(ckpt_dir)
    mazes_path = directory / "mazes.pkl"
    best_paths = (directory / "chaser_best.pkl", directory / "runner_best.pkl")
    if use_best and all(path.exists() for path in best_paths):
        chaser_path, runner_path = best_paths
    else:
        chaser_path = directory / "chaser_final.pkl"
        runner_path = directory / "runner_final.pkl"
    for path in (mazes_path, chaser_path, runner_path):
        if not path.exists():
            raise FileNotFoundError(f"找不到 {path}。请先运行训练。")
    maze_data = _load_unverified_legacy_pickle(mazes_path)
    maze = maze_data["mazes"][0] if isinstance(maze_data, dict) else maze_data[0]
    return (
        maze,
        _load_unverified_legacy_pickle(chaser_path),
        _load_unverified_legacy_pickle(runner_path),
    )


def load_run_checkpoints(
        run_root: str | Path,
        *,
        use_selected: bool = True,
        ) -> tuple[list, Any, Any, dict]:
    """Load a checksummed champion pair and its committed maze snapshot."""
    root = Path(run_root).resolve()
    manifest = load_run_manifest(root)
    if use_selected:
        selection_path = root / "metadata" / "selection.json"
        try:
            selection = _read_json(selection_path)
            generation = int(selection["generation"])
        except (CheckpointIntegrityError, KeyError, TypeError, ValueError) as error:
            raise FileNotFoundError(
                f"no valid selected pair exists at {selection_path}"
            ) from error
    else:
        generation = int(manifest["generation"])
        selection = None
    if generation < 0:
        raise FileNotFoundError("the run has no evaluated champion yet")
    values, generation_manifest = load_generation(root, generation)
    if selection is not None:
        candidate_variant = selection.get(
            "candidate_variant", CHAMPION_PAIR_VARIANT,
        )
        (
            chaser,
            runner,
            chaser_source,
            runner_source,
            chaser_sha256,
            runner_sha256,
        ) = resolve_generation_pair(
            values,
            generation_manifest,
            candidate_variant,
        )
        declared_sources = (
            selection.get("chaser_source", chaser_source),
            selection.get("runner_source", runner_source),
        )
        if declared_sources != (chaser_source, runner_source):
            raise CheckpointIntegrityError(
                "selection sources do not match its declared candidate variant"
            )
        expected = (
            selection.get("chaser_sha256"),
            selection.get("runner_sha256"),
        )
        actual = (chaser_sha256, runner_sha256)
        if expected != actual:
            raise CheckpointIntegrityError(
                "selection checksums do not match committed sources"
            )
    else:
        chaser = values["chaser_champion"]
        runner = values["runner_champion"]
    maze_value = values["mazes"]
    mazes = maze_value["mazes"] if isinstance(maze_value, dict) else maze_value
    return (
        mazes,
        chaser,
        runner,
        generation_manifest,
    )
