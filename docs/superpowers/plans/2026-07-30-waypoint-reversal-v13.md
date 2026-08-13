# Waypoint Reversal v13 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Teach neural policies not to run directly opposite their active waypoint while preserving every raw request and allowing perpendicular tactical alternatives.

**Architecture:** `NavigationGuard.resolve()` already observes the raw request, legal actions and current waypoint before movement. Add a raw-versus-waypoint reversal counter there; it is telemetry only and never changes controller/final actions or triggers recovery. Fold its frames into the existing 0.25-per-frame, 50-point combined oscillation budget and clean-navigation predicate, then version the guard and suite before a fresh smoke.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest.

---

### Task 1: Observe exact raw waypoint reversals

**Files:**
- Modify: `src/navigation_guard.py`
- Modify: `tests/test_navigation_guard.py`

- [ ] **Step 1: Write a failing public behavior test**

```python
def test_raw_action_opposite_waypoint_is_counted_without_override():
    env = GameEnv(_open_maze())
    env.step(
        3,
        0,
        chaser_requested_action=3,
        chaser_guarded=True,
    )
    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["waypoint_action"] == 4
    assert snapshot["raw_waypoint_reverse_frames"] == 1
    assert snapshot["raw_action"] == 3
    assert snapshot["controller_action"] == 3
    assert snapshot["final_action"] == 3
    assert snapshot["recovery_triggers"] == 0
```

- [ ] **Step 2: Verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py -k raw_action_opposite
```

- [ ] **Step 3: Implement telemetry-only reversal classification**

Store `waypoint_action` and increment `raw_waypoint_reverse_frames` only for exact cardinal opposites:

```python
opposites = {(1, 2), (2, 1), (3, 4), (4, 3)}
if (requested_action, waypoint_action) in opposites:
    self.raw_waypoint_reverse_frames += 1
```

Do not alter `controller_action`, `final_action`, recovery state or attempted-wall state.

- [ ] **Step 4: Prove perpendicular and aligned actions are not counted**

Add a test that requests action 1 and then action 4 for a rightward waypoint and asserts the counter remains unchanged. Run all guard tests.

### Task 2: Reuse the bounded oscillation fitness budget

**Files:**
- Modify: `src/neat_evaluator.py`
- Modify: `tests/test_neat_evaluator.py`

- [ ] **Step 1: Write a failing bounded-score test**

```python
stats = {
    "recovery_triggers": 0,
    "oscillation_frames": 0,
    "subcell_oscillation_frames": 0,
    "raw_waypoint_reverse_frames": 1000,
    "wall_streak_events": 0,
    "abab_events": 0,
    "subcell_oscillation_events": 0,
}
assert SelfPlayEvaluator._navigation_penalty(stats) == 50.0
assert SelfPlayEvaluator._clean_navigation_reward(stats) == 0.0
```

- [ ] **Step 2: Verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py -k waypoint_reverse
```

- [ ] **Step 3: Add the frames to the existing combined cap**

Add `raw_waypoint_reverse_frames` to the existing oscillation-frame sum and add it to the clean-navigation zero predicate. Do not create a new cap or change win/recovery rewards.

- [ ] **Step 4: Run guard and evaluator tests**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py tests\test_neat_evaluator.py
```

### Task 3: Version the behavior and suites

**Files:**
- Modify: `src/navigation_guard.py`
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`

- [ ] **Step 1: Change tests first**

Require:

```python
NAVIGATION_GUARD_VERSION == "waypoint-reversal-v6"
SUITE_VERSION == 11
DEVELOPMENT_SEED == 2026073003
SELECTION_SEED == 2026073004
FINAL_TEST_SEED == 2026071903
```

- [ ] **Step 2: Verify RED, update constants, and verify GREEN**

Keep `CURRENT_SENSOR_VERSION="nonstationary-policy-v11"`, 11 inputs, `STATE_VERSION=9`, maze version and speeds unchanged. Confirm the behavior hash changes.

### Task 4: Diagnose and smoke before formal training

**Files:**
- Create through CLI only: `runs/navigation-runner-waypoint-reversal-smoke-20260730-v1/`
- Create: `reports/diagnostics/2026-07-30-navigation-waypoint-reversal-*.json`

- [ ] **Step 1: Run full gates**

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

- [ ] **Step 2: Run a fresh 3-generation smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 20260730 --fresh --run-id navigation-runner-waypoint-reversal-smoke-20260730-v1 train-safe 3
```

Audit checksums, genome changes, final=champion, no-op and old final hash. Extend without seed to ten generations only if development metrics improve.

- [ ] **Step 3: Compare on development seed `2026073003`**

Use 24 maps and compare against the rejected v12 smoke and v11 generation 7. Require:

- both survival metrics move toward 25%–50% and 45%–65%;
- runner recovery, cell ABAB and same-cell oscillation materially decrease;
- raw waypoint reversals decrease rather than merely becoming guard overrides;
- chaser wall/recovery behavior does not regress materially.

- [ ] **Step 4: Enforce the formal gate**

Do not run a new 40-generation formal run unless one smoke generation demonstrates the combined direction above. Do not use selection seed `2026073004` or final seed `2026071903` during development.

### Task 5: Finish the original objective only after proof

**Files:**
- Modify: `AGENTS.md` only at final completion

- [ ] Run a unique fresh 40-generation run only after the development gate.
- [ ] Audit all committed generations and run suite v11 selection once.
- [ ] Use 4.25 only under the original navigation-pass/survival-low condition.
- [ ] Run final exactly once only after frozen selection.
- [ ] Complete the 12-map GUI matrix and 20 human-vs-runner games.
- [ ] Update the final report and `AGENTS.md`; do not commit/push without explicit authorization.
