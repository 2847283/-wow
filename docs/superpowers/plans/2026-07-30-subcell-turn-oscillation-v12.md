# Subcell Turn Oscillation v12 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make same-cell failed turns observable and train against them without changing raw neural requests or using a hidden movement override.

**Architecture:** Keep the v11 11-input neural interface and current movement physics. Extend bounded diagnostics with the eight frames preceding a recovery, then add a separate same-cell position-ABAB detector to `NavigationGuard`; it contributes to the existing bounded oscillation fitness penalty and clean-episode condition but does not trigger recovery or alter the final action. Version the guard and development/selection suite so old training cannot resume under the new scoring semantics.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest.

---

### Task 1: Preserve the pre-trigger action sequence

**Files:**
- Modify: `tools/diagnose_navigation.py`
- Modify: `tests/test_diagnose_navigation.py`

- [ ] **Step 1: Write the failing public diagnostic test**

Extend `test_recovery_examples_include_bounded_geometry_and_route_progress`:

```python
history = example["history"]
assert len(history) == 8
assert [item["frame"] for item in history] == list(range(23, 31))
assert all(item["raw_action"] == 0 for item in history)
assert all(item["before_cell"] == [1, 1] for item in history)
assert all(item["after_cell"] == [1, 1] for item in history)
```

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_diagnose_navigation.py
```

Expected: FAIL with missing `history`.

- [ ] **Step 3: Implement an eight-frame bounded list per role**

In `_trace_match`, retain only the latest eight serialized frame records:

```python
frame_history = {role: [] for role in ("chaser", "runner")}

frame_history[role].append({
    "frame": env.frame,
    "before_cell": list(before_cells[role]),
    "after_cell": list(after_cell),
    "before_position": before_positions[role],
    "after_position": [actor.x, actor.y],
    "goal": list(goals[role]),
    "raw_action": decisions[role].requested_action,
    "controller_action": decisions[role].action,
    "final_action": after["final_action"],
    "legal_actions": list(after["legal_actions"]),
    "waypoint": list(after["waypoint"]),
    "gains": observations[role][7:11],
})
frame_history[role] = frame_history[role][-8:]
```

Copy `frame_history[role]` into each bounded recovery example. Keep the existing maximum of eight examples.

- [ ] **Step 4: Run the focused test and verify GREEN**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_diagnose_navigation.py
```

Expected: PASS.

### Task 2: Detect same-cell position ABAB without movement override

**Files:**
- Modify: `src/navigation_guard.py`
- Modify: `tests/test_navigation_guard.py`

- [ ] **Step 1: Write the failing same-cell oscillation test**

```python
def test_same_cell_position_abab_is_observed_without_recovery():
    env = GameEnv(_open_maze())
    for action in (4, 3, 4, 3):
        env.step(action, 0, chaser_guarded=True)

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["subcell_oscillation_events"] == 1
    assert snapshot["subcell_oscillation_frames"] == 1
    assert snapshot["abab_events"] == 0
    assert snapshot["recovery_triggers"] == 0
    assert snapshot["raw_action"] == 3
    assert snapshot["final_action"] == 3
```

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py::test_same_cell_position_abab_is_observed_without_recovery
```

Expected: FAIL because the snapshot fields do not exist.

- [ ] **Step 3: Implement a bounded position-transition detector**

Add independent state:

```python
position_samples: list[tuple[float, float, tuple[int, int]]] | None = None
subcell_oscillation_events: int = 0
subcell_oscillation_frames: int = 0
subcell_oscillation_pair: frozenset[tuple[float, float]] | None = None
```

After each move, append `(actor.x, actor.y, cell)` and keep four samples. A new event exists only when:

```python
p0[:2] == p2[:2]
and p1[:2] == p3[:2]
and p0[:2] != p1[:2]
and len({p0[2], p1[2], p2[2], p3[2]}) == 1
and subcell_oscillation_pair is None
```

Increment `subcell_oscillation_frames` while the actor remains at either position, clear the pair when it leaves, and expose both fields in `snapshot()`. Do not call `_trigger()` and do not modify `raw_action`, `controller_action`, or `final_action`.

- [ ] **Step 4: Add a non-oscillating turn test and run GREEN**

```python
def test_same_cell_detector_ignores_monotonic_motion():
    env = GameEnv(_open_maze())
    for action in (4, 4, 4, 4):
        env.step(action, 0, chaser_guarded=True)
    assert env.navigation_snapshot("chaser")[
        "subcell_oscillation_events"
    ] == 0
```

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py
```

Expected: all pass.

### Task 3: Make the new bad behavior affect bounded fitness

**Files:**
- Modify: `src/neat_evaluator.py`
- Modify: `tests/test_neat_evaluator.py`

- [ ] **Step 1: Write the failing score test**

Add two otherwise identical navigation stats dictionaries, one with zero subcell frames and one with 1000:

```python
clean["subcell_oscillation_events"] = 0
clean["subcell_oscillation_frames"] = 0
thrashing["subcell_oscillation_events"] = 1
thrashing["subcell_oscillation_frames"] = 1000

assert evaluator._navigation_penalty(thrashing) == 50.0
assert evaluator._clean_navigation_reward(thrashing) == 0.0
```

- [ ] **Step 2: Run the focused test and verify RED**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py -k subcell
```

Expected: FAIL because subcell frames are not included.

- [ ] **Step 3: Reuse the existing bounded oscillation budget**

Change only the oscillation term:

```python
oscillation_frames = (
    float(stats.get("oscillation_frames", 0))
    + float(stats.get("subcell_oscillation_frames", 0))
)
```

Apply the existing `0.25` rate and `50` cap to the combined value. Add `subcell_oscillation_events` to the clean-navigation predicate. Win/loss rewards and recovery penalties remain unchanged.

- [ ] **Step 4: Run evaluator and guard tests**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py tests\test_neat_evaluator.py
```

Expected: all pass.

### Task 4: Version the scoring boundary and isolated suites

**Files:**
- Modify: `src/navigation_guard.py`
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_evaluation_suites.py`

- [ ] **Step 1: Write failing version assertions**

```python
assert NAVIGATION_GUARD_VERSION == "subcell-oscillation-v5"
assert SUITE_VERSION == 10
assert DEVELOPMENT_SEED == 2026073001
assert SELECTION_SEED == 2026073002
assert FINAL_TEST_SEED == 2026071903
```

- [ ] **Step 2: Run version tests and verify RED**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_io.py tests\test_evaluation_suites.py
```

Expected: FAIL on the old guard/suite identities.

- [ ] **Step 3: Update only the version identities**

Keep `CURRENT_SENSOR_VERSION="nonstationary-policy-v11"`, 11 network inputs, `STATE_VERSION=9`, speeds and final seed unchanged. Set the guard/suite/development/selection constants to the values above so `behavior_config_sha256` changes automatically.

- [ ] **Step 4: Run compatibility tests**

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_io.py tests\test_evaluation_suites.py tests\test_sensors.py tests\test_performance_eval.py
```

Expected: all pass; v3-v11 input compatibility and suite fingerprint isolation remain intact.

### Task 5: Prove the detector matches the failed-turn evidence

**Files:**
- Create: `reports/diagnostics/2026-07-30-navigation-v11-gen7-subcell-seed2026073001.json`

- [ ] **Step 1: Run the versioned diagnostic**

Run:

```powershell
.\venv\Scripts\python.exe -m tools.diagnose_navigation --candidate-run runs/navigation-runner-nonstationary-guard-v4-20260722-v1 --generation 7 --baseline-run runs/formal-20260716-v3 --seed 2026073001 --maze-count 24 --output reports/diagnostics/2026-07-30-navigation-v11-gen7-subcell-seed2026073001.json
```

- [ ] **Step 2: Inspect every bounded no-progress example**

Require the history to show whether raw action and position form same-cell reversal loops before recovery. If the new detector reports no subcell event near those examples, stop and revise the hypothesis before training.

### Task 6: Gate and run a fresh scoring smoke

**Files:**
- Create through CLI only: `runs/navigation-runner-subcell-penalty-smoke-20260730-v1/`

- [ ] **Step 1: Run current code gates**

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

The existing 3000-map evidence remains applicable because map generation is unchanged.

- [ ] **Step 2: Run a unique fresh three-generation smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 20260730 --fresh --run-id navigation-runner-subcell-penalty-smoke-20260730-v1 train-safe 3
```

Resume without a seed if interrupted. Audit checksums, manifest commit point, genome change, final=champion, temp files and completed no-op.

- [ ] **Step 3: Evaluate only on development seed `2026073001`**

Evaluate all smoke generations on 24 development maps. Extend the same run to ten total generations only if recovery or subcell dependence is improving. Do not use selection seed `2026073002`.

- [ ] **Step 4: Apply the formal-training gate**

Start a new 40-generation fresh run only if at least one development generation moves both survival metrics toward their target bands while materially reducing recovery and subcell oscillation compared with v11 generation 7. Otherwise preserve the smoke as rejected evidence and revise the behavior model.

### Task 7: Preserve held-out isolation and finish only on proof

**Files:**
- Modify: `AGENTS.md` only after the full objective passes

- [ ] **Step 1: Run selection only after the development gate**

Use seed `2026073002` exactly once for a fresh qualified formal run. Do not create a selection for the failed v11 run.

- [ ] **Step 2: Respect the speed and final gates**

Do not start runner speed 4.25 unless every navigation gate passes and route-greedy survival is below 25%. Do not run final seed `2026071903` without a frozen same-generation selection.

- [ ] **Step 3: Complete GUI/manual evidence and documentation**

After selection/final eligibility, verify the 12-map GUI matrix and 20 human-vs-runner games. Update `AGENTS.md` only after every acceptance item is proven. Do not commit or push without explicit user authorization.
