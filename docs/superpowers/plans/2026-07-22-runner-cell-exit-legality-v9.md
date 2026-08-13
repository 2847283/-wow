# Runner Cell-Exit Legality v9 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate runner sub-cell wall oscillation by making current-network legality describe an enterable neighboring cell and keeping departure gains stable until the next cell, while preserving v3-v8 read-only behavior and all selection/final isolation.

**Architecture:** `GameEnv` owns the versioned legality contract because sensing, controller masking, NavigationGuard and human input already share it. Current v9 combines neighbor-cell openness with the existing immediate collision check; old sensor versions keep the existing immediate-step rule. A fresh behavior hash and suite v7 prevent incompatible resume and selection leakage.

**Diagnostic addendum:** The first forced-v9 probe disproved the narrower wall-only hypothesis. Gen30 still alternated between the centre and a four-pixel offset in an open cell, because the runner-separation gains could reverse immediately after departure even while the waypoint continued forward. Current v9 therefore also uses departure-aligned gains while off-centre; v8 and older observation semantics remain unchanged.

**Smoke addendum:** The first ten-generation v9 smoke found a second failure mode: on held-out sparse maps the runner repeatedly emitted action `0`, waited for the 30-frame no-progress trigger, accepted one recovery advance, and stopped again. A fresh controlled smoke raised the all-clean episode reward from 100 to 300, but its best ten-generation development result was materially worse, so the experiment was rejected and the reward restored to 100. The rejected run remains immutable evidence.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest.

---

### Task 1: Version the legality contract

**Files:**
- Modify: `src/sensors.py`
- Modify: `src/game_env.py`
- Test: `tests/test_game_env.py`
- Test: `tests/test_sensors.py`

- [ ] **Step 1: Write the failing public-behavior test**

```python
def test_v9_legality_rejects_a_wall_neighbor_before_collision():
    env = GameEnv(_maze_with_wall_left_of_chaser())
    env.chaser.x += 4.0
    assert env.chaser.can_move(-CHASER_SPEED, 0.0, env.maze)
    assert 3 not in env.legal_actions("chaser")
    assert 3 in env.legal_actions(
        "chaser", sensor_version=sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
    )
```

- [ ] **Step 2: Run the focused test and verify RED**

Run: `./venv/Scripts/python.exe -m pytest -q tests/test_game_env.py::test_v9_legality_rejects_a_wall_neighbor_before_collision`

Expected: FAIL because current legality still accepts the within-cell step or the v8 constant is absent.

- [ ] **Step 3: Implement the minimal versioned legality rule**

```python
def legal_actions(self, role: str, *, sensor_version: str | None = None) -> set[int]:
    actor = self._actor(role)
    sensor_version = sensor_version or self.sensor_versions[role]
    cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
    legal = {0}
    for action in range(1, NUM_ACTIONS):
        unit_x, unit_y = ACTIONS[action]
        dx, dy = action_delta(action, role)
        neighbor_open = not self.maze.is_wall(
            cell[0] + int(unit_x), cell[1] + int(unit_y),
        )
        if actor.can_move(dx, dy, self.maze) and (
            sensor_version != CURRENT_SENSOR_VERSION or neighbor_open
        ):
            legal.add(action)
    return legal
```

Set `CURRENT_SENSOR_VERSION = "cell-exit-legality-v9"` and retain `BIPOLAR_LEGALITY_SENSOR_VERSION = "bipolar-legality-v8"` in every 11-input compatibility branch. `sense()` must pass its selected version into `legal_actions()`.

For current v9 only, pass `align_departure=True` to `direction_target_gains()`. When the actor is off-centre and has not just entered from another cell, encode the direction away from the current centre as `+1` and its reverse as `-1`; this keeps the observed commitment stable without changing the raw action or v8 behavior.

- [ ] **Step 4: Run game environment, sensor and controller tests**

Run: `./venv/Scripts/python.exe -m pytest -q tests/test_game_env.py tests/test_sensors.py tests/test_controller.py tests/test_navigation_guard.py`

Expected: all pass, with v3-v8 dimensions and old legality preserved.

### Task 2: Establish behavior and suite v7 isolation

**Files:**
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_performance_eval.py`

- [ ] **Step 1: Write failing version and seed assertions**

```python
assert SUITE_VERSION == 7
assert DEVELOPMENT_SEED == 2026072301
assert SELECTION_SEED == 2026072302
assert FINAL_TEST_SEED == 2026071903
assert payload["versions"]["sensor"] == "cell-exit-legality-v9"
```

- [ ] **Step 2: Run the focused tests and verify RED**

Run: `./venv/Scripts/python.exe -m pytest -q tests/test_evaluation_suites.py tests/test_checkpoint_io.py tests/test_performance_eval.py`

Expected: FAIL on suite/sensor expectations.

- [ ] **Step 3: Update suite constants only**

```python
SUITE_VERSION = 7
DEVELOPMENT_SEED = 2026072301
SELECTION_SEED = 2026072302
FINAL_TEST_SEED = 2026071903
```

The existing behavior hash automatically changes through `CURRENT_SENSOR_VERSION`; do not change `STATE_VERSION=9` or the final seed.

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run: `./venv/Scripts/python.exe -m pytest -q tests/test_evaluation_suites.py tests/test_checkpoint_io.py tests/test_performance_eval.py`

Expected: all pass and all suite fingerprint sets remain disjoint.

### Task 3: Prove the fix targets the observed recovery mode

**Files:**
- Modify: `tools/diagnose_navigation.py`
- Create: `tests/test_diagnose_navigation.py`
- Create: `reports/diagnostics/2026-07-22-navigation-v8-gen30-forced-v9-seed2026072301.json`

- [ ] **Step 1: Add a failing trace-schema test**

```python
assert example["maze_index"] == 0
assert example["before_position"] == [expected_x, expected_y]
assert example["after_position"] == [expected_after_x, expected_after_y]
assert "route_distance_before" in example
assert "route_distance_after" in example
```

- [ ] **Step 2: Add exact position, maze index and route-distance fields to recovery examples**

Pass `maze_index` into `_trace_match`, record actor positions and `navigation_goal_distance_pixels(role)` before and after `step`, and serialize those values only in the bounded eight-event example list.

- [ ] **Step 3: Run the forced-current development probe**

Run: `./venv/Scripts/python.exe -m tools.diagnose_navigation --candidate-run runs/navigation-runner-clean-hof-20260722-v1 --generation 30 --baseline-run runs/formal-20260716-v3 --seed 2026072301 --maze-count 24 --force-current-sensor --output reports/diagnostics/2026-07-22-navigation-v8-gen30-forced-v9-seed2026072301.json`

Expected: the `(24,3)` sub-cell `no-route-progress` pattern either disappears or changes into observable attempted-wall events; no event may vanish from raw-action telemetry.

### Task 4: Run safety gates and fresh smoke

**Files:**
- Create: `runs/navigation-runner-cell-exit-smoke-20260722-v1/` through the CLI only

- [ ] **Step 1: Run the full code and map gates**

Run: full pytest, `pip check`, `compileall`, `git diff --check`, then `python -m tools.validate_mazes --seeds 200` and `--seeds 1000` before formal training.

- [ ] **Step 2: Start a unique fresh three-generation smoke**

Run: `./venv/Scripts/python.exe ./main.py --seed 20260722 --fresh --run-id navigation-runner-cell-exit-smoke-20260722-v1 train-safe 3`

- [ ] **Step 3: Interrupt after gen0 and resume without seed**

Verify manifest gen0/next1 and no temporary files, terminate only the enumerated smoke process tree, then run `./venv/Scripts/python.exe ./main.py --run-id navigation-runner-cell-exit-smoke-20260722-v1 train-safe 3`.

- [ ] **Step 4: Verify transaction semantics**

Check all checksums, gen0/gen1 genome changes, final=champion, inherited seed, lock behavior and a hash-identical completed no-op.

### Task 5: Train and select without leakage

**Files:**
- Create: `runs/navigation-runner-cell-exit-20260722-v1/` through the CLI only

- [ ] **Step 1: Require a development improvement before long training**

On seed `2026072301`, require fewer runner recovery games than v8 gen30/38 without increasing wall or ABAB event games and without hiding raw attempted-wall requests.

- [ ] **Step 2: Run a unique fresh 40-generation training**

Run: `./venv/Scripts/python.exe ./main.py --seed 20260722 --fresh --run-id navigation-runner-cell-exit-20260722-v1 train-safe 40`.

- [ ] **Step 3: Audit and run suite v7 selection once**

Verify 40 committed generations, checksums, no-op and no temporary files, then run `./venv/Scripts/python.exe ./main.py --run-id navigation-runner-cell-exit-20260722-v1 select-best 24` exactly once with default seed `2026072302`.

- [ ] **Step 4: Respect the speed and final gates**

Do not start 4.25 unless one same-generation candidate passes every navigation gate while route-greedy survival is below 25%. Do not run final unless `selection.json` is frozen with all schema-v2 hard gates passed.

### Task 6: Finish held-out and human validation only after selection

**Files:**
- Modify: `reports/2026-07-22-navigation-runner-v8-pause.md`
- Modify: `AGENTS.md` only after every acceptance item is actually verified

- [ ] **Step 1: Run the one-time 48-map final if authorized by selection**

Run: `./venv/Scripts/python.exe ./main.py --run-id navigation-runner-cell-exit-20260722-v1 evaluate-final 48` with untouched seed `2026071903`.

- [ ] **Step 2: Complete real GUI and manual play evidence**

Verify 12 maps across all structures/variants, F3, turn buffer, R/N, auto-map, Esc/window close, and record 20 human-vs-runner outcomes.

- [ ] **Step 3: Update final documentation**

Record every improvement and regression, preserve the access-violation containment caveat, update `AGENTS.md` to the proven version, and report Git status. Do not commit or push without explicit user authorization.
