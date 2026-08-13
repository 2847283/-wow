# AI Navigation, Comfortable Mazes, and Runner v4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver one versioned, test-first navigation/maze/runner upgrade that preserves every existing run, makes play/watch controllable, and permits a one-shot final only after the specified selection gates pass.

**Architecture:** `GameEnv` owns one stateful `NavigationGuard` per role and applies it only when a caller marks a decision as neural; this keeps scripted baselines semantically unchanged while sharing the same guard in training, evaluation, play, and watch. Maze comfort, sensor semantics, model input adaptation, behavior hashing, selection gates, and report schemas are separate deep modules with small public interfaces. Existing v3 manifests remain readable, but state v8 cannot resume under v4 behavior.

**Tech Stack:** Python 3.12.7, pygame-ce 2.5.7, neat-python 2.0.0, pytest 9.1.1, PowerShell.

---

## Non-negotiable evidence boundary

- Baseline: `75 passed in 3.30s` at `6edf0f0` on branch `things2`.
- User-owned worktree item: untracked `AGENTS.md`; preserve it until the final version-sync task.
- Protected tree fingerprints use sorted `relative-path`, byte length, and per-file SHA-256 rows, then SHA-256 the UTF-8 row stream:

| Existing tree | Files | Baseline fingerprint |
|---|---:|---|
| `checkpoints/` | 247 | `aca1625cb86edeb1da8529d351b96ccae157de7e9fac1150a10d33f1df2747da` |
| `runs/_legacy/` | 248 | `b91e4ad344be1189abdbf717971a5c6db6758a1bdf89439d1be4e66dcec71b21` |
| `runs/behavior-smoke-20260716/` | 28 | `d7061678983fc13d5776e1e63c9ac9ce40a9519da0a494be095f18ed12c7b1ff` |
| `runs/formal-20260716/` | 112 | `f8f1a86e03db87c058dd95881d750ceb5539aa5ca8c5ead421bc8dc7b6581540` |
| `runs/formal-20260716-v2/` | 217 | `f83bf9e0f0ea06af103169fea8da0690754f8dd99187ec811bb5d4830b9d17f5` |
| `runs/formal-20260716-v3/` | 288 | `7a20feed35db0acd11217468345f85305bbafea0f51df5bf49b0e9afdc702fcd` |
| `runs/smoke-20260716/` | 6 | `a29d3312e8343149460f311d569c2df7480a9febe8be663e194b95668fb16ad7` |
| `runs/smoke-20260716-v2/` | 28 | `20dcb814e0ac03d3f979887fc0ce976bd9daef46712d225c0fc80cecb4ce96c3` |
| `runs/wall-input-smoke-20260716/` | 28 | `14252c013ac4a388fbc18d94efd6fafd6197f0057332d1643a3dfdf40cc4b302` |

- `runs/formal-20260716-v3/evaluations/final.json` must remain `f45ac8bf722364213f5cc3469f5c876ac5cb6bcabd343ede374580353d1976fd`.
- Never edit/remove/move any protected file. New work uses only new unique run IDs.
- Do not create a Git commit or push: the user requested implementation/evaluation, not publication.

### Task 1: NavigationGuard tracer bullet and event telemetry

**Files:**
- Create: `src/navigation_guard.py`
- Create: `tests/test_navigation_guard.py`
- Modify: `config/game_config.py`
- Modify: `src/game_env.py`
- Modify: `tests/test_game_env.py`

- [ ] **Step 1: RED — illegal-request streak triggers a bounded recovery**

```python
def test_eight_illegal_requests_trigger_waypoint_recovery(open_env):
    for _ in range(7):
        open_env.step(4, 0, chaser_requested_action=1, chaser_attempted_wall=True,
                      chaser_guarded=True)
    assert open_env.navigation_snapshot("chaser")["recovery_triggers"] == 0
    open_env.step(4, 0, chaser_requested_action=1, chaser_attempted_wall=True,
                  chaser_guarded=True)
    snap = open_env.navigation_snapshot("chaser")
    assert snap["recovery_triggers"] == 1
    assert snap["recovery_reason"] == "illegal-request-streak"
```

- [ ] **Step 2: Run the single test and confirm it fails because the guard API does not exist**

Run: `.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py::test_eight_illegal_requests_trigger_waypoint_recovery`

- [ ] **Step 3: GREEN — add the minimal public guard interface**

```python
@dataclass
class NavigationGuard:
    role: str
    def resolve(self, env, *, requested_action: int, controller_action: int,
                attempted_wall: bool) -> int: ...
    def observe(self, env, *, action: int, before: tuple[float, float]) -> None: ...
    def snapshot(self) -> dict[str, object]: ...
```

`GameEnv.step` calls `resolve` before movement and `observe` after movement only for `*_guarded=True`. Original requested action and `attempted_wall` remain the source of wall telemetry.

- [ ] **Step 4: RED→GREEN vertical slices for each remaining guard behavior**

Add and pass one test at a time for: 8 consecutive actual blocks; 30 no-cell/no-half-cell-progress frames; ABAB detection; waypoint recovery action legality; early exit on a new cell or half-cell target progress; forced exit at 20 frames; 30-frame cooldown; trigger/duration totals; maximum illegal, blocked, and no-progress streaks; blocked-30 episode flag; raw/controller/final actions and recovery reason in the debug snapshot.

Run after each slice: `.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py tests\test_game_env.py`

- [ ] **Step 5: GREEN — expose bounded reward constants**

```python
NAV_ILLEGAL_STREAK_FRAMES = 8
NAV_BLOCKED_STREAK_FRAMES = 8
NAV_NO_PROGRESS_FRAMES = 30
NAV_PROGRESS_RESET_PIXELS = CELL / 2.0
NAV_RECOVERY_MAX_FRAMES = 20
NAV_RECOVERY_COOLDOWN_FRAMES = 30
NAV_RECOVERY_PENALTY = 20.0
NAV_RECOVERY_PENALTY_CAP = 100.0
NAV_OSCILLATION_FRAME_PENALTY = 0.25
NAV_OSCILLATION_PENALTY_CAP = 50.0
```

### Task 2: Apply the guard without changing scripted baseline semantics

**Files:**
- Modify: `src/neat_evaluator.py`
- Modify: `src/performance_eval.py`
- Modify: `src/play_loop.py`
- Modify: `src/watch_loop.py`
- Modify: `tests/test_neat_evaluator.py`
- Modify: `tests/test_performance_eval.py`

- [ ] **Step 1: RED — neural `ActionDecision` is guarded; integer scripts are not**

```python
def test_run_match_guards_network_decisions_but_not_stationary_ints(monkeypatch):
    neural = ActionDecision(action=4, requested_action=1, attempted_wall=True)
    guarded = run_match(lambda _env: neural, lambda _env: 0, maze)
    scripted = run_match(lambda _env: 4, lambda _env: 0, maze)
    assert guarded.chaser_recovery_triggers > 0
    assert scripted.chaser_recovery_triggers == 0
```

- [ ] **Step 2: GREEN — preserve the value type before normalization**

Evaluation and training mark a role guarded iff its actor returned `ActionDecision`. Play guards only the AI role; watch guards both AI roles. Route-greedy, stationary, and seeded-random remain raw integer policies.

- [ ] **Step 3: RED→GREEN — bound navigation fitness penalties**

```python
penalty = min(100.0, stats["recovery_triggers"] * 20.0)
penalty += min(50.0, stats["oscillation_frames"] * 0.25)
```

Assert both role scores remain non-negative, each cap is enforced, and the capture/survival reward still dominates the maximum navigation deductions.

### Task 3: Comfortable maze generation and versioned validation

**Files:**
- Modify: `src/maze.py`
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_maze.py`
- Modify: `tests/test_evaluation_suites.py`

- [ ] **Step 1: RED — public comfortable-route predicate**

```python
def test_one_cell_pinches_are_removed_before_connectivity_check():
    component = comfortable_component(grid, start)
    assert target not in component
    assert not has_comfortable_route(grid, start, target)
```

- [ ] **Step 2: GREEN — remove opposite-wall pinches, then BFS**

An open cell is uncomfortable when both vertical neighbors are walls or both horizontal neighbors are walls. `comfortable_component` traverses only remaining open cells.

- [ ] **Step 3: RED→GREEN — two-cell explicit doors**

Corridor comb walls use two adjacent open cells; sampled parallel columns differ by at least three. Rooms build every divider first, then carve non-overlapping two-cell door segments. Each `Maze.explicit_doors` entry records orientation, divider coordinate, segment start, and length `2`, and `validate_explicit_doors` confirms the recorded cells are open.

- [ ] **Step 4: RED→GREEN — sparse and random starts require one comfortable component**

Sparse generation retries layouts without a comfortable start-to-start route. `with_random_starts` selects both starts from one comfortable component and applies minimum route distance within that component.

- [ ] **Step 5: Add deterministic scans**

CI test loops 200 seeds per kind and checks dimensions, boundaries, connectivity, legal starts, explicit door length, and comfortable start route. Before formal training run the same validator with 1000 seeds per kind.

### Task 4: Last-pressed human input and F3 diagnostics

**Files:**
- Create: `src/human_input.py`
- Create: `tests/test_human_input.py`
- Modify: `src/play_loop.py`
- Modify: `src/watch_loop.py`
- Modify: `src/renderer.py`
- Modify: `tests/test_fallbacks.py`

- [ ] **Step 1: RED — last press, six-frame buffer, and legal held fallback**

```python
buffer = HumanInputBuffer(turn_buffer_frames=6)
assert buffer.decide({4}, [4], {0, 4}) == 4
assert buffer.decide({1, 4}, [1], {0, 4}) == 4
assert buffer.decide({1, 4}, [], {0, 1, 4}) == 1
```

- [ ] **Step 2: GREEN — stateful input interface**

```python
class HumanInputBuffer:
    def decide(self, held_actions: set[int], pressed_actions: list[int],
               legal_actions: set[int]) -> int: ...
```

Quick taps remain buffered for six frames. A blocked preferred direction falls back to the most recently pressed still-held legal direction. The action is always passed through the ordinary `GameEnv` collision path.

- [ ] **Step 3: RED→GREEN — F3 debug overlay**

Play/watch toggle a boolean on `pygame.K_F3`. Renderer receives two navigation snapshots and draws raw request, controller result, final action, legal directions, illegal/blocked/no-progress streaks, waypoint, recovery reason, active frames, and cooldown. F3 does not change simulation state.

### Task 5: Sensor v4, tactical runner target, and v3 zero-padding

**Files:**
- Modify: `src/sensors.py`
- Modify: `src/game_env.py`
- Modify: `src/controller.py`
- Modify: `src/neat_network.py`
- Modify: `config/neat_config.txt`
- Modify: `config/neat_config_small.txt`
- Modify: `tests/test_sensors.py`
- Modify: `tests/test_controller.py`
- Modify: `tests/test_neat_evaluator.py`

- [ ] **Step 1: RED — v4 is 11 inputs in the stable order**

```python
assert len(env.sense("runner", sensor_version=PREVIOUS_SENSOR_VERSION)) == 7
assert len(env.sense("runner", sensor_version=CURRENT_SENSOR_VERSION)) == 11
assert sensor_input_size(PREVIOUS_SENSOR_VERSION) == 7
assert sensor_input_size(CURRENT_SENSOR_VERSION) == 11
```

Order is waypoint dx/dy, normalized opponent route distance, U/D/L/R legality, then U/D/L/R role gain.

- [ ] **Step 2: GREEN — per-direction gains**

For a legal neighboring cell, chaser gain is current route distance minus next distance; runner gain is next route distance minus current distance. Divide by `CELL`, clamp to `[-1, 1]`, and use `0` for illegal directions.

- [ ] **Step 3: RED→GREEN — runner tactical frontier**

Build a runner-centered BFS to radius 8. Select the deepest reachable frontier; if any candidates have more than one exit, remove leaf candidates. Rank by distance from chaser, exit count, then fixed ascending `(y, x)` coordinates. Recompute from current runner/opponent cells; cache only by both cells and sensor version.

- [ ] **Step 4: RED→GREEN — old observations pad with zeros**

`Controller.decide` reads `len(net.input_nodes)`. It pads a shorter versioned observation with trailing zeros and rejects observations longer than the network input count. Assert a v3 seven-value observation reaches an 11-input network as the same seven values plus four zeros.

- [ ] **Step 5: Set `num_inputs = 11` in both NEAT configs and run compatibility tests**

Run: `.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py tests\test_controller.py tests\test_neat_evaluator.py tests\test_fallbacks.py`

### Task 6: Seeded-random training pressure and behavior identity

**Files:**
- Create: `src/behavior_config.py`
- Modify: `src/neat_evaluator.py`
- Modify: `src/resilient_training.py`
- Modify: `src/checkpoint_io.py`
- Modify: `tests/test_neat_evaluator.py`
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_resilient_training.py`

- [ ] **Step 1: RED→GREEN — rotating seeded-random runner**

Pass `generation` into `SelfPlayEvaluator`. Each chaser plays one deterministic random runner on `mazes[generation % len(mazes)]`; increment a distinct `seeded_random` count and score only the chaser. Preserve current, Hall of Fame, stationary, and route-greedy coverage.

- [ ] **Step 2: RED→GREEN — state v9 and behavior hash**

```python
STATE_VERSION = 9
MAZE_VERSION = "comfortable-routes-v2"
CURRENT_SENSOR_VERSION = "runner-tactical-gain-v4"
```

`behavior_config_payload` includes role speeds, every navigation/reward constant, state/manifest/sensor/maze versions, training frame limit, and NEAT input count. Canonical compact sorted JSON produces `behavior_config_sha256`.

- [ ] **Step 3: Persist and validate identity**

New state/root/generation manifests contain `maze_version` and `behavior_config_sha256`. Resume expects exact state, config, NEAT, sensor, maze, and behavior hashes. Generic loaders still accept old manifest metadata for read-only load; any v8 training resume under v4 fails before a worker starts.

### Task 7: Schema v2 metrics and frozen selection hard gates

**Files:**
- Modify: `src/performance_eval.py`
- Modify: `src/checkpoint_selection.py`
- Modify: `src/evaluation_suites.py`
- Modify: `main.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `tests/test_checkpoint_selection.py`
- Modify: `tests/test_evaluation_suites.py`

- [ ] **Step 1: RED→GREEN — episode and summary event metrics**

Add per-role wall-streak event, ABAB event, recovery dependency, blocked-30 episode, total/max recovery frames, and maximum streak fields. Summary event rates are episode counts divided by games; schema v2 serializes them alongside existing metrics.

- [ ] **Step 2: RED→GREEN — exact selection gates**

```python
passed = (
    0.25 <= greedy.runner_survival_rate <= 0.50
    and 0.45 <= self_play.runner_survival_rate <= 0.65
    and both_roles_blocked_30_rate == 0.0
    and both_roles_wall_event_rate <= 0.05
    and both_roles_abab_event_rate <= 0.05
    and both_roles_recovery_dependency_rate <= 0.10
    and both_roles_max_recovery_frames <= 20
    and random_runner.chaser_capture_rate >= baseline_random_capture - 0.02
)
```

Evaluate `runs/formal-20260716-v3` once on the same new selection maps to establish `baseline_random_capture`. Filter all generation candidates through the gates before ranking. If none pass, raise a gate error and do not create `metadata/selection.json`.

- [ ] **Step 3: Freeze selection and guard final**

Selection v2 uses seed `2026071902`, writes once, and records baseline metrics, all thresholds, observed values, pass status, suite fingerprints, and selected same-generation hashes. Final v2 uses seed `2026071903`, requires a frozen schema-v2 passed selection, and remains write-once. Old schema-v1 selection/final files are readable for play/watch/evaluate but never rewritten.

- [ ] **Step 4: Add development evaluation without selection leakage**

Add `--generation N evaluate-run MAPS` using development default seed `2026071901`. It evaluates one committed generation without writing selection or final and can compare against formal v3 on exactly the same development suite.

### Task 8: Automated gates and fresh smoke run

**Files:**
- Modify only code/tests needed by failures; do not modify protected artifacts.

- [ ] Run direct tests for navigation, environment, maze, input, sensor/controller, evaluator, checkpoint compatibility, selection, and reports.
- [ ] Run `.\venv\Scripts\python.exe -m pytest -q`.
- [ ] Run `.\venv\Scripts\python.exe -m pip check`.
- [ ] Run `.\venv\Scripts\python.exe -m compileall -q main.py config src tests`.
- [ ] Run `git diff --check` and `git status --short --branch`.
- [ ] Run 1000 seeds per maze kind with the production validator.
- [ ] Start `nav-runner-smoke-20260719-v1` with seed `20260719`, `--fresh`, target 3; interrupt only an uncommitted worker, resume without a seed, and finish generation 2.
- [ ] Verify lock rejection, manifest/checksums, no temp files, gen0/gen1 genome changes, final equals gen2 champion, and a completed `train-safe 3` is a byte-identical no-op.
- [ ] Recompute every protected fingerprint and old final hash.

### Task 9: Development gate, formal branch, selection, and one-shot final

**Files:**
- Create: `reports/2026-07-19-navigation-runner-v4-evaluation.md`
- Modify: `AGENTS.md` only after all executed evidence is known.

- [ ] Evaluate formal v3 and the smoke candidate on a development suite using seed `2026071901`; do not read either old or new final JSON for tuning.
- [ ] If the development/navigation gate passes, train fresh `navigation-runner-20260719-v1` for 40 generations at runner speed `4.0`.
- [ ] Run selection v2 on 24 maps with seed `2026071902`.
- [ ] If navigation gates pass but runner route-greedy survival is below `25%`, leave v1 intact, set only runner speed to `4.25`, use fresh `navigation-runner-20260719-v2`, repeat smoke/40 generations/selection, and do not try `4.5`.
- [ ] If no candidate passes every hard gate, do not run final; report the gate failure with all observed regressions.
- [ ] If selection freezes, run exactly one 48-map final v2 with seed `2026071903`; save and report the result regardless of outcome and never tune against it.
- [ ] Manually verify 12 displayed maps across corridor/rooms/sparse, mirrors, and swaps; verify input buffer, R/N, auto-switch, F3, Esc/close, and zero residual pygame processes.
- [ ] Play at least 20 human-chaser games and record captures; the target band is 8–12, but report the actual result without altering the final suite.
- [ ] Update `AGENTS.md` to the actually delivered versions, run IDs, selection/final state, test count, metrics, remaining access-violation risk, and exact commands.
- [ ] Run final automated gates and protected-hash comparison. Report Git branch, commit/push as “not performed”, and whether the worktree is clean apart from intended changes/new ignored runs.

## Self-review

- Spec coverage: navigation diagnostics/recovery, map comfort, human input, tactical sensors, random pressure, behavior identity, old-run read compatibility, hard gates, schemas, smoke/resume, development/formal/final boundaries, GUI validation, protected hashes, and final `AGENTS.md` sync all have explicit tasks.
- Placeholder scan: no `TBD`, `TODO`, or unbounded “add tests” steps remain.
- Type consistency: callers pass `ActionDecision` for neural actors and raw `int` for scripts; versioned sense returns 7 or 11 and controller owns zero-padding; selection/final consume the same schema-v2 metric names.
