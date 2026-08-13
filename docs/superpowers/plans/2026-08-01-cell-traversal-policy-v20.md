# Cell Traversal Policy V20 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the between-centres two-state feedback that makes a neural actor cross a cell boundary, reverse, receive the opposite entry/history observation, and cross back again.

**Architecture:** `GameEnv` will record one executed traversal direction when an actor first leaves a cell centre and hold it until the actor reaches any cell centre. A new current sensor v14 will use that stable direction both for the four directional gain values and for the final four one-hot values; it will never override an action or change legality/physics. Sensor v13 retains instantaneous previous-action and immediate-entry semantics for read-only old runs. All v19 training pressure, reward, speed, guard, route-horizon, and map rules remain unchanged so this is one behavioral variable.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, transactional `train-safe`.

---

### Task 1: Specify a stable between-centres observation

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `tests/test_game_env.py`
- Modify: `src/sensors.py`
- Modify: `src/game_env.py`

- [ ] **Step 1: Write one failing public traversal test**

Add an open-maze test that starts the chaser at a cell centre, moves left far
enough to cross the boundary, then takes one right step back across that same
boundary without reaching either centre:

```python
def test_current_observation_holds_traversal_direction_across_boundary_bounce():
    env = GameEnv(_open_horizontal_maze())

    for _ in range(3):
        env.step(3, 0)
    before_bounce = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )

    env.step(4, 0)
    after_bounce = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )

    assert before_bounce[7:11] == [0.0, 0.0, 1.0, -1.0]
    assert after_bounce[7:11] == before_bounce[7:11]
    assert before_bounce[11:15] == [0.0, 0.0, 1.0, 0.0]
    assert after_bounce[11:15] == before_bounce[11:15]
```

The test observes only the public `step()` and `sense()` behavior. It must not
assert a forced final action because v14 is sensor state, not a controller.

- [ ] **Step 2: Run the test and verify RED**

```powershell
.\venv\Scripts\python.exe -c "import faulthandler,main,pytest; faulthandler.enable(); main._suppress_windows_crash_dialogs(); raise SystemExit(pytest.main(['-q','tests/test_sensors.py::test_current_observation_holds_traversal_direction_across_boundary_bounce']))"
```

Expected: fail because v13 flips both entry gains and action history after the
rightward bounce.

- [ ] **Step 3: Add version-local traversal state**

In `src/sensors.py` retain v13 explicitly and introduce v14:

```python
CURRENT_SENSOR_VERSION = "cell-traversal-policy-v14"
ACTION_HISTORY_SENSOR_VERSION = "action-history-policy-v13"
```

Both versions remain 15 inputs. Add `ACTION_HISTORY_SENSOR_VERSION` to every
15/11-value tactical-target, bipolar-legality, and compatibility tuple where
v13 previously entered through `CURRENT_SENSOR_VERSION`.

In `GameEnv.__init__`/`reset()` add:

```python
self.traversal_actions: dict[str, int] = {}
# reset
self.traversal_actions = {"chaser": 0, "runner": 0}
```

Change `_record_cell_entry` to receive the executed final `action`. When an
actor starts a moved, non-zero step exactly at a cell centre and has no active
traversal, record that action. Do not change it while the actor is between
centres. Clear it after the actor reaches any cell centre:

```python
started_centered = before == cell_center(*before_cell)
moved = (actor.x, actor.y) != before
if (
    self.traversal_actions[role] == 0
    and action != 0
    and moved
    and started_centered
):
    self.traversal_actions[role] = action
if (actor.x, actor.y) == cell_center(*after_cell):
    self.traversal_actions[role] = 0
```

Pass the final guarded chaser/runner actions from `step()` to
`_record_cell_entry`. Keep `entered_from_cells` and `last_actions` unchanged
for old versions.

- [ ] **Step 4: Drive current gains and one-hot from the stable direction**

Extend `direction_target_gains` with a public optional argument:

```python
committed_action: int = 0,
```

Validate `committed_action in range(5)`. When non-zero, return zeroes except
`+1` for that direction and `-1` for its cardinal opposite. In
`GameEnv.sense`, pass `self.traversal_actions[role]` only for v14. Pass
`entered_from_cells[role]` for v13 and earlier compatible sensors as before.

For the final four v14 inputs use:

```python
traversal_action = self.traversal_actions[role]
features.extend(
    1.0 if traversal_action == action else 0.0
    for action in (1, 2, 3, 4)
)
```

Keep v13's four values based on `last_actions[role]`.

- [ ] **Step 5: Verify centre release and reset**

Extend the tracer test until the actor reaches a centre and assert the v14
one-hot returns to four zeroes. Add a reset assertion in `test_game_env.py`.
Run both focused test modules and require GREEN.

### Task 2: Prove old sensor semantics remain read-only compatible

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `tests/test_controller.py`
- Modify: `tests/test_checkpoint_io.py`

- [ ] **Step 1: Add one failing v13 compatibility assertion**

At the same post-bounce position assert:

```python
old = env.sense(
    "chaser", sensor_version=sensors.ACTION_HISTORY_SENSOR_VERSION,
)
assert old[11:15] == [0.0, 0.0, 0.0, 1.0]
assert sensors.sensor_input_size(
    sensors.ACTION_HISTORY_SENSOR_VERSION,
) == 15
```

Also retain the existing v12 length-11 and v3 length-7 assertions. Verify RED
before the compatibility constant exists, then GREEN after Task 1.

- [ ] **Step 2: Cover zero-padding and stationary contracts**

Assert the current 15-input network accepts v3 (7), v4-v12 (11), and v13 (15)
observations through the existing controller padding. Assert v11 still forbids
action 0, while v12-v14 allow it.

- [ ] **Step 3: Make the behavior boundary resume-incompatible**

Update the checkpoint behavior test to require sensor
`cell-traversal-policy-v14`. The existing canonical payload already includes
the current sensor version, so no new numeric hash field is added. Confirm the
new hash differs from v19
`2537900d8a846a65c673c65929be3b3280e50a641c6d11fb6bc87752347e03ec`.

### Task 3: Isolate v20 development and selection

**Files:**
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/evaluation_suites.py`

- [ ] **Step 1: Change the suite contract first**

Require:

```python
assert SUITE_VERSION == 18
assert DEVELOPMENT_SEED == 2026080112
assert SELECTION_SEED == 2026080113
assert FINAL_TEST_SEED == 2026071903
```

Update final-selection fixture expectations to suite 18 and selection seed
`2026080113`.

- [ ] **Step 2: Verify RED, update only the isolated constants, then GREEN**

Run evaluation-suite and performance-evaluation tests. Confirm training,
development, selection, and final fingerprints remain pairwise disjoint. Do
not evaluate selection or final.

### Task 4: Run gates and a causal old-candidate probe

**Files:**
- No new persistent artifact for the probe

- [ ] **Step 1: Run Python gates strictly serially**

Run directly related pytest, full pytest, `pip check`, and `compileall` as
separate faulthandler/error-mode guarded processes, then run
`git diff --check`. A supervisor/native exit stops the experiment. Do not
parallelize Python or retry an abnormal read-only process.

- [ ] **Step 2: Force v16 generation 2 through v14 on its already-viewed suite**

Load generation 2 from
`runs/navigation-runner-action-history-smoke-20260801-v1`, construct a
`GenomeBundle` with `sensor_version=CURRENT_SENSOR_VERSION`, and evaluate the
already-viewed 24-map development seed `2026080101`. Print only
`ai_self_play`, `route_greedy_vs_runner`, and `chaser_vs_random` summaries.

The safety probe passes if both runner blocked-30 rates remain zero and the new
semantics do not create wall-event games in both neural-runner matchups. This
probe is off-distribution and is not a training-performance gate; its purpose
is to reject a mechanically unsafe observation before starting a new run.

### Task 5: Fresh smoke and frozen continuation gate

**Files:**
- Create through CLI only: `runs/navigation-runner-cell-traversal-smoke-20260801-v1/`
- Create after evaluation: `reports/2026-08-01-navigation-runner-v20-training-pause.md`

- [ ] **Step 1: Create the unique fresh smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080114 --fresh --run-id navigation-runner-cell-traversal-smoke-20260801-v1 train-safe 3
```

Audit every checksum, root/state generation agreement, both populations'
champion changes, final-equals-champion hashes, temporary paths, selection and
final absence, plus an exact seedless `train-safe 3` no-op. Preserve every
worker retry as evidence.

- [ ] **Step 2: Establish suite-18 formal baseline**

Evaluate `formal-20260716-v3` generation 31 on 24 development maps with seed
`2026080112`. This sets the exact chaser-vs-random regression floor.

- [ ] **Step 3: Evaluate smoke generations 0 through 2**

Use only development seed `2026080112`. For self-play and route-greedy record
survival, wall events, ABAB, recovery dependency, blocked-30, and maximum
recovery length; also record chaser-vs-random capture.

- [ ] **Step 4: Apply the predeclared continuation gate**

Resume without a seed to ten generations only if at least one generation has:

- self-play runner survival 45%-65%;
- route-greedy runner survival 25%-50%;
- both blocked-30 rates zero;
- runner wall and ABAB event rates at most 5% in both matchups;
- runner recovery dependency at most 25% in both matchups;
- chaser-vs-random capture no more than two percentage points below the formal
  v3 baseline on the same suite-18 maps.

If no generation passes, stop at three and preserve a rejection report. If one
passes, resume the same run without a seed to ten, evaluate generations 3-9 on
the same development seed, and require the original exact 10% recovery gate
before formal training.

### Task 6: Preserve the formal, selection, final, and human gates

**Files:**
- Modify: `AGENTS.md` only after the complete objective is proven

- [ ] If the 10-generation development gate passes, start a separate unique
  fresh 40-generation run with seed `2026080115` and run id
  `navigation-runner-cell-traversal-20260801-v1`.
- [ ] Audit all committed generations, then run suite-18 selection seed
  `2026080113` once against same-generation joint pairs.
- [ ] Use runner speed 4.25 only if every navigation gate passes while route
  survival is below 25%; otherwise keep 4.0.
- [ ] Run final seed `2026071903` exactly once only after schema-v2 selection
  freezes a model.
- [ ] Complete the 12-map GUI matrix and 20 human-chaser games, report every
  improvement/regression, and update `AGENTS.md` only when every original
  requirement is proven.
- [ ] Do not commit or push without explicit user authorization.

## Self-review

- Spec coverage: v20 targets the observed cell-boundary ABAB loop without
  weakening diagnostics, penalties, recovery limits, legality, collision, or
  old-run compatibility.
- Tradeoff control: a held traversal direction removes input flicker but may
  temporarily describe a direction the policy no longer wants; because it is
  observation-only, the network remains free to reverse and safety physics are
  unchanged.
- Evidence fit: existing v16 gen2 traces show gain/history inversion exactly
  across the offending boundary; existing gen7 proves low ABAB alone is not
  sufficient, so every continuation decision retains joint survival and
  random-regression gates.
- Placeholder scan: all paths, symbols, versions, seeds, run ids, thresholds,
  commands, and conditional outcomes are explicit.
- Type consistency: traversal actions are integers 0-4; v14 and v13 are 15
  inputs, v4-v12 are 11, and v1/v3 are 7.
- Safety: all Python work remains serial, modal dialogs are suppressed, native
  exits are not retried outside the transactional training supervisor, and the
  final seed remains unchanged and unseen.
