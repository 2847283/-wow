# Dual Action State Policy V22 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make both an actor's between-centres traversal intent and its latest actually executed action observable so a neural policy can distinguish forward motion from a masked or voluntary reversal without any action override.

**Architecture:** Preserve v15 as a read-only 15-input sensor, then introduce current sensor v16 with 19 inputs. Its first 15 values are byte-for-byte the v15 observation (immediate entry gains plus held traversal U/D/L/R); its last four values are the latest final action actually applied after masking and NavigationGuard. Movement, legality, physics, guard thresholds, rewards, speeds, opponent coverage, route horizon, tactical goal selection, and maps remain unchanged, making the four appended values the only behavioral variable.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, disposable development evaluation, transactional `train-safe`.

---

## Diagnostic basis and rejected alternatives

The suite-19 v21 generation-2 trace is authoritative evidence for this slice:

- self-play runner: 264/286 recoveries were `no-route-progress`, and 23/24 games had same-cell position oscillation;
- route-greedy runner: 64/65 recoveries were `no-route-progress`, and 23/24 games had same-cell position oscillation;
- examples repeatedly show a held traversal value while the controller's final action alternates, sometimes because the raw request alternates and sometimes because a locally legal masked action changes near a wall;
- chaser-vs-random also shows 19/24 chaser games with same-cell oscillation and only 7/24 captures.

Two development-only probes were rejected:

- holding one action until the next centre removed same-cell oscillation but migrated the failure into cell-level ABAB; neural recovery remained 24/24 in both runner matchups;
- mapping an illegal requested action to stop made bad wall requests visible but raised recovery triggers and did not remove voluntary same-cell reversal.

V22 therefore adds state but never changes an action.

### Task 1: Specify the combined public observation

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `src/sensors.py`
- Modify: `src/game_env.py`

- [ ] **Step 1: Write one failing boundary-observation test**

Replace the current v21-only assertions with a public `step()`/`sense()`
contract that observes current v16 and preserved v15 at the same positions:

```python
def test_current_exposes_traversal_intent_and_latest_executed_action():
    from src.maze import Maze

    cols, rows = 10, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (4, 3), (8, 3)))

    for _ in range(3):
        env.step(3, 0)
    before = env.sense("chaser")
    env.step(4, 0)
    after = env.sense("chaser")
    old_v15 = env.sense(
        "chaser",
        sensor_version=sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
    )

    assert len(before) == len(after) == 19
    assert before[7:11] == [0.0, 0.0, 1.0, -1.0]
    assert after[7:11] == [0.0, 0.0, -1.0, 1.0]
    assert before[11:15] == after[11:15] == [0.0, 0.0, 1.0, 0.0]
    assert before[15:19] == [0.0, 0.0, 1.0, 0.0]
    assert after[15:19] == [0.0, 0.0, 0.0, 1.0]
    assert old_v15 == after[:15]
```

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py::test_current_exposes_traversal_intent_and_latest_executed_action
```

Expected: fail because current v15 has only 15 values and no preserved-v15 constant.

- [ ] **Step 3: Add the v15/v16 version boundary**

In `src/sensors.py` define:

```python
CURRENT_SENSOR_VERSION = "dual-action-state-policy-v16"
TRAVERSAL_HISTORY_SENSOR_VERSION = "traversal-history-policy-v15"
CELL_TRAVERSAL_SENSOR_VERSION = "cell-traversal-policy-v14"
ACTION_HISTORY_SENSOR_VERSION = "action-history-policy-v13"
```

Add v15 anywhere current v15 previously selected tactical targets, bipolar
legality, immediate entry gains, stationary-action support, or a 15-input
compatibility path. Current v16 uses the same branches as v15.

In `GameEnv.sense`, append traversal U/D/L/R for current v16, v15, and v14.
Then append latest final-action U/D/L/R only for current v16:

```python
if sensor_version == CURRENT_SENSOR_VERSION:
    previous_action = self.last_actions[role]
    features.extend(
        1.0 if previous_action == action else 0.0
        for action in (1, 2, 3, 4)
    )
```

Keep v15 at exactly 15 values, v14/v13 at 15, v4-v12 at 11, and v1/v3 at 7.

- [ ] **Step 4: Verify centre release and reset without changing latest action**

Extend the same test until the actor reaches a centre. Require the traversal
slice `[11:15]` to clear while latest action `[15:19]` still reports the last
executed direction. After `reset()`, require both slices to be zero. Run only
the focused test and require GREEN.

### Task 2: Preserve all old interfaces and update the NEAT boundary

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `tests/test_game_env.py`
- Modify: `tests/test_controller.py`
- Modify: `config/neat_config.txt`
- Modify: `config/neat_config_small.txt`

- [ ] **Step 1: Add failing version and input-size assertions**

Require:

```python
assert sensors.CURRENT_SENSOR_VERSION == "dual-action-state-policy-v16"
assert (
    sensors.TRAVERSAL_HISTORY_SENSOR_VERSION
    == "traversal-history-policy-v15"
)
assert sensors.sensor_input_size(sensors.CURRENT_SENSOR_VERSION) == 19
assert sensors.sensor_input_size(
    sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
) == 15
```

Keep explicit assertions for v13/v14=15, v4-v12=11, and v1/v3=7.

- [ ] **Step 2: Run the size tests and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py tests\test_game_env.py tests\test_controller.py
```

Expected: fail on the new sensor identity, length 19, and 19-input padding.

- [ ] **Step 3: Update both NEAT configs and padding coverage**

Set `num_inputs = 19` in both NEAT configs. Change the controller compatibility
test to use a 19-input fake network and require zero padding:

```python
assert padded_v3 == v3 + [0.0] * 12
assert padded_v12 == v12 + [0.0] * 8
assert padded_v15 == v15 + [0.0] * 4
assert padded_v16 == v16
```

No controller-selection rule changes.

- [ ] **Step 4: Run sensor/environment/controller tests and require GREEN**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py tests\test_game_env.py tests\test_controller.py
```

### Task 3: Version behavior identity and isolate suite 20

**Files:**
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/evaluation_suites.py`

- [ ] **Step 1: Change behavior and suite assertions first**

Require:

```python
assert payload["versions"]["sensor"] == "dual-action-state-policy-v16"
assert SUITE_VERSION == 20
assert DEVELOPMENT_SEED == 2026080120
assert SELECTION_SEED == 2026080121
assert FINAL_TEST_SEED == 2026071903
```

Update final-selection fixture expectations and error text from suite 19 to
suite 20 and from selection seed `2026080117` to `2026080121`.

- [ ] **Step 2: Run the boundary tests and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_io.py tests\test_evaluation_suites.py tests\test_performance_eval.py
```

- [ ] **Step 3: Update only suite identity and verify GREEN**

Set the suite constants above. Confirm train/development/selection/final
fingerprints remain pairwise disjoint. Confirm `behavior_config_sha256` differs
from v21
`7bb17f6e5df4e5fce9eeed80b4a788127e36683d1ec9e09fe9d205177509d567`.

### Task 4: Prove the implementation changes observation only

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `tests/test_performance_eval.py`

- [ ] **Step 1: Add a public first-15 equivalence test**

Across a deterministic sequence containing forward motion, a voluntary
reversal, a masked request resolved by `Controller`, a guard recovery frame,
and a centre arrival, require:

```python
assert env.sense("runner")[:15] == env.sense(
    "runner",
    sensor_version=sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
)
```

At every step assert the new final four encode the `final_action` exposed by
`navigation_snapshot`, not `raw_action` or `controller_action`.

- [ ] **Step 2: Run RED then implement only missing compatibility wiring**

Do not add an action override, legality branch, guard trigger, reward term, or
new config value. Run the focused tests after each minimal wiring change.

- [ ] **Step 3: Run directly related and full gates serially**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py tests\test_game_env.py tests\test_controller.py tests\test_checkpoint_io.py tests\test_evaluation_suites.py tests\test_neat_evaluator.py tests\test_performance_eval.py tests\test_disposable_evaluation.py
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

Run Python commands strictly serially with crash dialogs suppressed. Any native
exit stops the experiment and is not retried outside the existing generation
supervisor.

### Task 5: Fresh v22 smoke and frozen continuation gate

**Files:**
- Create through CLI only:
  `runs/navigation-runner-dual-action-state-smoke-20260801-v1/`
- Create after development evaluation:
  `reports/2026-08-01-navigation-runner-v22-training-pause.md`

- [ ] **Step 1: Train a unique fresh three-generation smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080122 --fresh --run-id navigation-runner-dual-action-state-smoke-20260801-v1 train-safe 3
```

Audit every generation checksum, root/state generation agreement, distinct
champion hashes, final-equals-champion, temporary files, selection/final
absence, worker retries, and an exact seedless `train-safe 3` no-op.

- [ ] **Step 2: Establish the suite-20 formal baseline once**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080120 --run-id formal-20260716-v3 --generation 31 evaluate-run 24
```

Use one disposable worker. Record all metrics and derive the exact discrete
chaser-vs-random floor. Do not retry an abnormal worker.

- [ ] **Step 3: Evaluate v22 generations 0-2 exactly once each**

Use only development seed `2026080120`, 24 maps, and disposable one-attempt
workers. Record self-play and route survival, both roles' wall/ABAB/blocked30,
recovery dependency and maximum recovery duration, plus random capture.

- [ ] **Step 4: Apply the unchanged continuation gate**

Resume seedless to ten only if one generation has all of:

- self-play runner survival 45%-65%;
- route-greedy runner survival 25%-50%;
- both roles' blocked30 rates zero;
- runner wall and ABAB rates at most 5% in self-play and route-greedy;
- runner recovery dependency at most 25% in both matchups;
- maximum recovery duration at most 20 frames;
- chaser-vs-random capture no more than two percentage points below formal v3
  on the identical suite-20 maps.

If none pass, preserve and report the rejected three-generation run. If one
passes, resume the same run without a seed to ten, evaluate generations 3-9 on
the same development seed, and require the original exact 10% recovery gate
before formal training.

### Task 6: Preserve the full objective and held-out gates

**Files:**
- Modify: `AGENTS.md` only after all original acceptance evidence exists

- [ ] If a ten-generation candidate passes the exact development gate, create
  fresh formal run `navigation-runner-dual-action-state-20260801-v1` with seed
  `2026080123` and train to 40 generations.
- [ ] Audit all 40 committed generations, then run suite-20 selection seed
  `2026080121` once across same-generation joint pairs.
- [ ] Keep runner speed 4.0 unless every navigation gate passes while route
  survival is below 25%; only then create a fresh 4.25 branch.
- [ ] Run final seed `2026071903` exactly once only after schema-v2 selection
  freezes a model.
- [ ] Complete the 12-map real GUI matrix and 20 human-chaser games. Record
  capture count, regressions, process cleanup, and the access-violation
  containment caveat.
- [ ] Update `AGENTS.md` only when every original requirement is proven. Do not
  commit or push without explicit user authorization.

## Self-review

- Spec coverage: v22 directly targets the observed same-cell ambiguity while
  preserving raw requests, attempted-wall statistics, bounded recovery,
  movement physics, original rewards, maps, input behavior, and held-out gates.
- Placeholder scan: every symbol, path, version, seed, run id, threshold, and
  conditional outcome is explicit; no implementation placeholder remains.
- Type consistency: traversal and latest-action states are integer actions
  0-4 encoded U/D/L/R; v16 is 19 inputs, v13-v15 are 15, v4-v12 are 11, and
  v1/v3 are 7.
- Tradeoff control: the network gains state clarity at the cost of four inputs;
  no action is made easier or hidden, and the first-15 equivalence test proves
  the prior v15 observation remains intact.
- Safety: all evaluation remains disposable and one-attempt, training remains
  transactional, selection/final seeds remain isolated, and native faults are
  contained but not described as fixed.
