# Training Safety and Real AI Behavior Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. This run uses inline execution because the user explicitly requested continuous execution in the current task.

**Goal:** Make every NEAT run isolated and transactionally recoverable, replace the runner's wall-camping behavior with measurable escape behavior, and prove improvement once on a 48-map independent final suite before committing and pushing `things2`.

**Architecture:** Keep legacy three-input genomes loadable, but make observations role-aware and mask locally illegal actions at controller time. Store each completed generation as an immutable directory; atomically replace the root state mirror and commit a checksum manifest last, so a loader can always return the last complete generation. Separate deterministic train, selection, and final map suites, select a same-generation chaser/runner pair, and reserve the final suite for one post-selection comparison against preserved legacy champions.

**Tech Stack:** Python 3.12, neat-python 2.0.0, pygame-ce, pytest, JSON manifests, SHA-256, Windows/POSIX file locking, GitHub Actions.

---

## File map

- `src/project_paths.py`: absolute project/config/run paths resolved from `__file__`.
- `src/run_layout.py`: run-id validation, custom state-path layout, legacy migration, latest-run pointer, and exclusive training lock.
- `src/checkpoint_io.py`: atomic byte/JSON/pickle writes, fsync, checksums, manifest validation, committed-state and selected-checkpoint loading.
- `src/resilient_training.py`: safe resume/fresh semantics, per-generation worker supervision, Hall of Fame state, and transactional generation commit.
- `src/training_loop.py`: NEAT population transition and champion selection primitives only; legacy unsafe output path is removed from the CLI.
- `src/sensors.py`: bounded per-target BFS distance-field cache, legacy chase waypoint, role-aware escape waypoint, and unclipped route normalization.
- `src/controller.py`, `src/game_env.py`: legal-action masking plus wall, stagnation, visited-cell, and route-progress telemetry.
- `src/policies.py`: stationary, seeded-random, and route-greedy scripted policies shared by training and evaluation.
- `src/evaluation_suites.py`, `src/maze.py`: deterministic disjoint train/selection/final suites with multiple structures, random starts, mirrors, and swapped starts.
- `src/neat_evaluator.py`: current-population, Hall of Fame, and scripted-baseline evaluation with bounded behavior shaping.
- `src/performance_eval.py`: rich metrics, JSON reports, legacy comparison, and one-shot final evaluation marker.
- `src/checkpoint_selection.py`: same-generation joint pair selection on the selection suite only.
- `main.py`: `--fresh`, `--run-id`, `--state-path`, safe training, selection, evaluation, play, and watch routing.
- `tests/test_resilient_training.py`, `tests/test_checkpoint_io.py`, `tests/test_checkpoint_selection.py`, `tests/test_performance_eval.py`: direct safety and evaluation coverage.
- `tests/test_sensors.py`, `tests/test_controller.py`, `tests/test_game_env.py`, `tests/test_training_loop.py`: behavior and lifecycle regression coverage.
- `pytest.ini`, `requirements.txt`, `requirements-dev.txt`, `README.md`, `.github/workflows/ci.yml`, `.gitignore`: stable tooling, dependency split, documentation, and CI.

### Task 1: Stabilize paths and root-level pytest

**Files:**
- Create: `src/project_paths.py`
- Create: `pytest.ini`
- Modify: `config/game_config.py`
- Modify: `.gitignore`
- Test: `tests/test_checkpoint_io.py`

- [ ] **Step 1: Write failing path and collection tests**

```python
def test_neat_config_path_is_absolute_and_exists():
    from config.game_config import NEAT_CONFIG_PATH
    assert NEAT_CONFIG_PATH.is_absolute()
    assert NEAT_CONFIG_PATH.is_file()
```

- [ ] **Step 2: Run the focused test and root collection**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_checkpoint_io.py -q`

Expected: the new test fails because the path is a relative string; root collection also reproduces the legacy cache-directory permission error.

- [ ] **Step 3: Add file-relative project paths and pytest exclusions**

```python
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
RUNS_ROOT = PROJECT_ROOT / "runs"
LEGACY_CHECKPOINTS = PROJECT_ROOT / "checkpoints"
```

Set `NEAT_CONFIG_PATH = CONFIG_DIR / "neat_config.txt"`. Configure `testpaths = tests`, local `--basetemp=.pytest-tmp`, and `norecursedirs` for virtual environments, runs, checkpoints, disabled files, and legacy pytest cache directories.

- [ ] **Step 4: Verify root collection**

Run: `venv312\\Scripts\\python.exe -m pytest --collect-only -q`

Expected: all tests collect without traversing inaccessible legacy cache directories.

### Task 2: Build transactional checkpoint I/O

**Files:**
- Rewrite: `src/checkpoint_io.py`
- Create: `tests/test_checkpoint_io.py`

- [ ] **Step 1: Write failing atomicity, checksum, corruption, and compatibility tests**

```python
def test_checksum_mismatch_is_rejected(committed_run):
    committed_run.chaser_path.write_bytes(b"corrupt")
    with pytest.raises(CheckpointIntegrityError, match="checksum"):
        load_committed_generation(committed_run.root)

def test_incompatible_sensor_version_is_rejected(committed_run):
    with pytest.raises(CheckpointCompatibilityError, match="sensor"):
        load_committed_generation(committed_run.root, expected_sensor_version="other")
```

Also inject an `os.replace` failure before manifest replacement and assert that loading still returns the prior committed generation.

- [ ] **Step 2: Implement atomic writers and validation**

```python
def atomic_write_bytes(path: Path, payload: bytes) -> None:
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    with temporary.open("wb") as handle:
        handle.write(payload)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    fsync_directory(path.parent)
```

Add `atomic_pickle_dump`, `atomic_json_dump`, `sha256_file`, safe relative-path resolution, manifest schema validation, checksum-before-unpickle, and explicit `CheckpointIntegrityError` / `CheckpointCompatibilityError` exceptions.

- [ ] **Step 3: Implement immutable generation transactions**

Write champions, `chaser_final.pkl`, `runner_final.pkl`, `mazes.pkl`, and `state.pkl` into a unique staging directory. Fsync every file, atomically rename the directory to `generations/000000`, atomically replace the custom root state mirror, and atomically replace `manifest.json` last. The root manifest records run id, seed, completed generation, next generation, neat version, config hash, sensor version, and every file checksum.

- [ ] **Step 4: Run direct checkpoint tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_checkpoint_io.py -q`

Expected: checksum corruption and incompatible versions are rejected; an interrupted transaction loads the prior generation.

### Task 3: Add run isolation, migration, locking, and safe resume

**Files:**
- Create: `src/run_layout.py`
- Rewrite: `src/resilient_training.py`
- Modify: `main.py`
- Create: `tests/test_resilient_training.py`

- [ ] **Step 1: Write failing resume-contract tests**

Cover these exact cases: omitted seed inherits state seed; completed target is a no-op; `--fresh` creates a new run; explicit seed mismatch rejects; config hash mismatch rejects; state version mismatch rejects; a second lock holder rejects; a failed worker retries the same generation; custom `state_path` keeps state, generations, mazes, manifests, and selection metadata under its parent.

- [ ] **Step 2: Implement run resolution and exclusive locking**

```python
@dataclass(frozen=True)
class RunPaths:
    root: Path
    state_path: Path
    manifest_path: Path
    generations_dir: Path
    lock_path: Path
```

Use `msvcrt.locking(..., LK_NBLCK, 1)` on Windows and `fcntl.flock(..., LOCK_EX | LOCK_NB)` elsewhere. The lock is released by the OS on process death.

- [ ] **Step 3: Preserve and migrate legacy artifacts**

On the first fresh run, copy the entire legacy `checkpoints/` tree to a unique `runs/_legacy/<timestamp>/checkpoints/`, write a SHA-256 migration inventory, and never modify the source tree. If a requested run path already exists, reject instead of overwriting it.

- [ ] **Step 4: Implement safe run semantics**

Load the committed manifest before choosing a seed. If no seed is supplied, use its seed; if a seed/config/state/sensor/neat version differs, raise a compatibility error. If `next_generation >= target`, print a completed no-op and do not initialize. Only `fresh=True` creates initial populations, and fresh creation always uses a new empty run directory.

- [ ] **Step 5: Keep worker commits generation-scoped**

The worker loads the manifest-committed state, evaluates one generation, builds the next population, updates Hall of Fame, and calls the generation transaction. The supervisor retries nonzero worker exits without advancing the manifest.

- [ ] **Step 6: Run direct safety tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_resilient_training.py tests/test_checkpoint_io.py -q`

Expected: every resume, mismatch, lock, crash, isolation, and no-overwrite case passes.

### Task 4: Replace all-pairs routes with role-aware cached distance fields

**Files:**
- Rewrite: `src/sensors.py`
- Modify: `src/maze.py`
- Modify: `config/game_config.py`
- Modify: `tests/test_sensors.py`

- [ ] **Step 1: Write failing sensor behavior tests**

```python
def test_runner_waypoint_increases_route_distance_from_chaser():
    dx, dy, _ = observe(runner_x, runner_y, chaser_x, chaser_y, maze, role="runner")
    assert route_distance_after(dx, dy) > route_distance_before

def test_common_initial_distance_is_not_clipped():
    assert observe(cx, cy, rx, ry, maze, role="chaser")[2] < 1.0
```

Also assert the distance-field cache is bounded and stores one field per requested target rather than an all-pairs table.

- [ ] **Step 2: Implement per-target BFS caching**

Use an `OrderedDict` stored on each maze. A field is an `array('h')` with one distance per grid cell. Cache at most `ROUTE_FIELD_CACHE_SIZE` targets and evict least-recently-used fields.

- [ ] **Step 3: Implement escape and legacy waypoint modes**

Chaser v2 follows the opponent target field. Runner v2 chooses a reachable escape target maximizing route distance from the chaser, then follows the escape-target field. Legacy v1 keeps the opponent-directed waypoint so preserved champions can be compared faithfully.

- [ ] **Step 4: Fix normalization**

Normalize by `2 * (maze.cols + maze.rows) * CELL`, with a minimum of one cell, and clip only after division. This keeps ordinary start distances below `1.0` while preserving a bounded network input.

- [ ] **Step 5: Run sensor and crash regression tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_sensors.py -q`

Expected: runner guidance increases separation, common routes do not saturate, and generating fields for 48 maps completes without native failure.

### Task 5: Add legal actions and behavior telemetry

**Files:**
- Modify: `src/square.py`
- Modify: `src/game_env.py`
- Modify: `src/controller.py`
- Modify: `src/play_loop.py`
- Modify: `src/watch_loop.py`
- Modify: `tests/test_controller.py`
- Modify: `tests/test_game_env.py`

- [ ] **Step 1: Write failing legal-mask and telemetry tests**

Assert the controller records an illegal raw argmax, chooses the highest-scoring legal fallback, and never sends a blocked move. Assert `GameEnv` counts wall attempts, stagnant frames, consecutive stagnation, unique visited cells, and route progress per role.

- [ ] **Step 2: Implement action decisions**

```python
@dataclass(frozen=True)
class ActionDecision:
    action: int
    requested_action: int
    attempted_wall: bool
```

`Controller.decide(observation, legal_actions)` returns this structure; `Controller.act` remains backward-compatible and returns only the action id.

- [ ] **Step 3: Implement environment legality and telemetry**

Add `Square.can_move`, `GameEnv.legal_actions(role)`, per-role wall/stagnation counters, visited-cell sets, and route start/best/final distances. Update GUI loops to request role-aware observations and legal actions.

- [ ] **Step 4: Run focused tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_controller.py tests/test_game_env.py tests/test_fallbacks.py -q`

Expected: legal masking and telemetry pass without changing the five-action output contract.

### Task 6: Build disjoint map suites and shared scripted policies

**Files:**
- Create: `src/policies.py`
- Create: `src/evaluation_suites.py`
- Modify: `src/maze.py`
- Create: `tests/test_evaluation_suites.py`

- [ ] **Step 1: Write failing suite-isolation tests**

Generate train, selection, and final suites and assert their grid/start fingerprints are disjoint. Assert the 48-map final suite contains corridor, rooms, and sparse structures, random starts, horizontal mirrors, and swapped-start variants.

- [ ] **Step 2: Add connected structure generators and transforms**

Keep corridor generation, add connected rooms and sparse-obstacle generators, choose seeded open-cell spawn pairs with a minimum route separation, and implement immutable mirror/swap transforms.

- [ ] **Step 3: Add deterministic suite builders**

Use separate fixed namespace seeds for selection and final data; training receives only per-generation RNG seeds. Build variants in groups of four so `make_final_suite(48)` returns exactly 48 maps.

- [ ] **Step 4: Move baseline policies to a shared module**

Expose stationary, seeded-random, and route-greedy decisions without importing evaluation code from training.

- [ ] **Step 5: Run suite tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_evaluation_suites.py tests/test_maze.py -q`

Expected: all suites are deterministic, connected, structurally varied, and pairwise disjoint.

### Task 7: Train against Hall of Fame and scripted baselines

**Files:**
- Rewrite: `src/neat_evaluator.py`
- Modify: `config/game_config.py`
- Modify: `tests/test_neat_evaluator.py`
- Modify: `tests/test_training_loop.py`

- [ ] **Step 1: Write failing mixed-opponent and shaping tests**

Assert each genome receives current-population games, a bounded historical-opponent sample when available, and its role-specific scripted baseline. Assert runner score improves with more visited cells and escape progress, and falls with wall/stagnation behavior while survival remains the dominant reward.

- [ ] **Step 2: Implement bounded Hall of Fame state**

Persist at most `HALL_OF_FAME_SIZE` evaluated champion pairs in state, tagged with generation and checksum. Add the current pair only after successful evaluation and include sampled historical opponents in the next generation.

- [ ] **Step 3: Implement bounded behavior rewards**

Read exploration, escape-progress, wall, and stagnation weights from `config/game_config.py`. Keep the maximum shaping contribution below the survival/capture outcome gap.

- [ ] **Step 4: Preserve lifecycle proof**

Update the two-generation transaction test to load immutable generation manifests and assert gen0/gen1 signatures differ and each manifest's final champion equals that generation's evaluated champion.

- [ ] **Step 5: Run evaluator and lifecycle tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_neat_evaluator.py tests/test_training_loop.py -q`

Expected: mixed opponents, behavior shaping, actual genome transition, and final semantics pass.

### Task 8: Select one compatible pair and implement rich one-shot evaluation

**Files:**
- Rewrite: `src/checkpoint_selection.py`
- Rewrite: `src/performance_eval.py`
- Create: `tests/test_checkpoint_selection.py`
- Create: `tests/test_performance_eval.py`

- [ ] **Step 1: Write failing selection tests**

Create two synthetic committed generations where the individually best roles come from different generations. Assert selection returns one same-generation pair using a max-min joint key, writes checksummed selection metadata, and never reads the final-suite builder.

- [ ] **Step 2: Implement joint selection**

Evaluate every committed generation pair on selection maps only. Compute chaser baseline score, runner route-greedy score, self-play behavior metrics, and a joint key whose first component is the weaker role score. Persist only the winning generation and exact champion checksums.

- [ ] **Step 3: Write failing rich-metric and one-shot tests**

Assert capture rate, survival rate, frames, closest/final route distance, wall rate, stagnation rate, visited cells, and route progress are serialized. Assert a second final evaluation attempt rejects without overwriting the first report.

- [ ] **Step 4: Implement final comparison**

In one final-suite pass, evaluate the selected pair, stationary/random/route-greedy baselines, preserved legacy final/best pairs in legacy sensor mode, and Hall of Fame champions. Write `evaluations/final.json` atomically only if absent.

- [ ] **Step 5: Run direct selection and evaluation tests**

Run: `venv312\\Scripts\\python.exe -m pytest tests/test_checkpoint_selection.py tests/test_performance_eval.py -q`

Expected: no cross-generation splicing, no selection leakage, complete metrics, and one-shot enforcement.

### Task 9: Finish CLI, dependencies, docs, and CI

**Files:**
- Modify: `main.py`
- Modify: `requirements.txt`
- Create: `requirements-dev.txt`
- Create: `README.md`
- Create: `.github/workflows/ci.yml`

- [ ] **Step 1: Add CLI parsing tests**

Cover `train-safe --fresh --run-id`, resume with omitted seed, custom `--state-path`, `select-best --run-id`, `evaluate-final --run-id`, and `play/watch --run-id`.

- [ ] **Step 2: Route all commands through run manifests**

Unsafe `train` prints a deprecation error directing users to `train-safe`; play/watch default to the latest selected run and reject corrupt or incompatible manifests.

- [ ] **Step 3: Split dependencies**

Keep `pygame-ce` and exact `neat-python==2.0.0` in `requirements.txt`; put pytest in `requirements-dev.txt`; remove unused numpy.

- [ ] **Step 4: Document exact workflows and artifact layout**

Document install, fresh training, resume, no-op semantics, custom state paths, selection, one-shot final evaluation, play/watch controls, immutable generation layout, manifest recovery, and legacy migration.

- [ ] **Step 5: Add CI**

Use Python 3.12, install both requirement files, run `python -m pytest`, then `python -m compileall -q main.py config src tests`.

### Task 10: Verification, training, evaluation, and publication

**Files:**
- Generate outside Git: `runs/<run-id>/...`
- Update: `baselines/2026-07-16-pre-optimization.json` only with the preserved-checkpoint re-evaluation section if produced during the single final comparison

- [ ] **Step 1: Run all static and unit gates**

Run:

```powershell
venv312\Scripts\python.exe -m pytest -q
venv312\Scripts\python.exe -m pip check
venv312\Scripts\python.exe -m compileall -q main.py config src tests
```

Expected: all commands exit zero.

- [ ] **Step 2: Run a three-generation fresh smoke and resume simulation**

Run:

```powershell
venv312\Scripts\python.exe main.py --seed 20260716 --fresh --run-id smoke-20260716 train-safe 2
venv312\Scripts\python.exe main.py --run-id smoke-20260716 train-safe 3
```

Kill or inject failure into the unfinished generation, then resume the same command. Verify manifest generation 2, distinct gen0/gen1 genomes, final equals gen2, no half-written generation, and original legacy hashes unchanged.

- [ ] **Step 3: Manually verify play/watch**

Launch both commands against the smoke selection, verify a visible window, keyboard controls, automatic watch map rotation, `N`/`R`, and clean `Esc`/close exit with no remaining Python process.

- [ ] **Step 4: Run bounded formal training**

Create a fresh formal run with a fixed seed. Train in resumable blocks, selecting only on the selection suite after each block. Continue while the selection behavior gate improves; change only one configured reward/schedule parameter per bounded retry.

- [ ] **Step 5: Enforce the behavior gate before final evaluation**

Require materially lower runner wall rate and higher visited-cell count than preserved legacy behavior on the selection suite, with no chaser capture regression against stationary/random baselines. Fitness alone is not a pass.

- [ ] **Step 6: Select and evaluate final exactly once**

Select the same-generation pair on the selection suite, then run `evaluate-final` with at least 48 maps once. If the final report does not beat the preserved legacy pair and runner behavior does not improve, do not claim completion; record the failed gate and resume a new bounded training run without reusing the final report for selection.

- [ ] **Step 7: Review, commit, and push**

Run `git diff --check`, inspect the full diff, confirm generated runs remain ignored, commit intentional source/test/docs changes, push `things2` to `https://github.com/2847283/-new-things.git`, and finish with `git status --short --branch` showing a clean branch synchronized with `origin/things2`.

## Self-review

- Spec coverage: every requested safety semantic, atomic artifact, direct test module, behavior metric, opponent source, dataset split, engineering cleanup, manual smoke, long training gate, one-shot final test, and Git publication step maps to a task above.
- Placeholder scan: implementation signatures, commands, expected failures, and acceptance results are explicit; no deferred implementation marker remains.
- Type consistency: `RunPaths`, `ActionDecision`, root/generation manifests, sensor versions, and same-generation selection are named consistently across production and tests.
