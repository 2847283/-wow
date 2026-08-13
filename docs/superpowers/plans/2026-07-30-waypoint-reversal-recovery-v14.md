# Waypoint Reversal Recovery v14 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Break repeated raw movement directly opposite the active waypoint early enough for training to experience a successful route, while keeping every intervention visible, penalized and bounded by the existing recovery contract.

**Architecture:** Add a sliding eight-frame boolean window to `NavigationGuard`. Four exact raw/waypoint reversals in that window trigger the existing waypoint recovery with reason `waypoint-reversal-pattern`; recovery still lasts at most 20 frames and cools down for 30. Raw/controller/final actions, trigger counts and dependency gates remain separate, so the intervention cannot be mistaken for a good neural policy.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest.

---

### Task 1: Trigger bounded recovery on a repeated reversal pattern

**Files:**
- Modify: `config/game_config.py`
- Modify: `src/navigation_guard.py`
- Modify: `src/behavior_config.py`
- Modify: `tests/test_navigation_guard.py`
- Modify: `tests/test_checkpoint_io.py`

- [ ] **Step 1: Write a failing public behavior test**

```python
def test_four_waypoint_reversals_in_eight_frames_trigger_recovery():
    env = _horizontal_open_env()
    for _ in range(3):
        env.step(
            0, 0,
            chaser_requested_action=3,
            chaser_guarded=True,
        )
    assert env.navigation_snapshot("chaser")["recovery_triggers"] == 0

    env.step(
        0, 0,
        chaser_requested_action=3,
        chaser_guarded=True,
    )
    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["waypoint_reverse_window_count"] == 4
    assert snapshot["recovery_triggers"] == 1
    assert snapshot["recovery_reason"] == "waypoint-reversal-pattern"
    assert snapshot["raw_action"] == 3
    assert snapshot["controller_action"] == 0
    assert snapshot["final_action"] == 4
```

- [ ] **Step 2: Verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py -k four_waypoint_reversals
```

- [ ] **Step 3: Implement the sliding window and existing recovery call**

Add:

```python
NAV_WAYPOINT_REVERSE_WINDOW_FRAMES = 8
NAV_WAYPOINT_REVERSE_TRIGGER_COUNT = 4
```

Append the current reversal boolean in `resolve()`, retain the last eight, and call:

```python
if (
    not cooling_down
    and sum(self.waypoint_reverse_window)
        >= NAV_WAYPOINT_REVERSE_TRIGGER_COUNT
):
    self._trigger(env, "waypoint-reversal-pattern")
```

Clear the window after recovery finishes. Expose only the current count in `snapshot()`. Reuse existing recovery duration, cooldown, penalty and dependency telemetry.

- [ ] **Step 4: Add thresholds to the behavior hash**

Add both values under `payload["navigation"]` and assert them in `test_behavior_config_hash_covers_navigation_rewards_and_versions`.

- [ ] **Step 5: Run guard/checkpoint tests**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_navigation_guard.py tests\test_checkpoint_io.py
```

### Task 2: Version guard and isolated suites

**Files:**
- Modify: `src/navigation_guard.py`
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`

- [ ] Change tests first to require guard `waypoint-reversal-recovery-v7`, suite 12, development seed `2026073005`, selection seed `2026073006`, and unchanged final seed `2026071903`.
- [ ] Verify RED, update constants, and verify GREEN.
- [ ] Keep sensor v11, 11 inputs, `STATE_VERSION=9`, maze version and speeds unchanged.

### Task 3: Gate and fresh smoke

**Files:**
- Create through CLI only: `runs/navigation-runner-reversal-recovery-smoke-20260730-v1/`

- [ ] Run full pytest, pip check, compileall and `git diff --check`.
- [ ] Run a unique fresh three-generation smoke with seed `20260730`.
- [ ] Audit manifest/checksums, genome changes, final=champion, no-op, temp files and old final hash.
- [ ] Evaluate only on development seed `2026073005`; extend without seed to ten generations only if route/self survival or recovery dependence improves.
- [ ] Deep-diagnose promising generations and require raw reversal frames and recovery dependency to decline together. A model that moves only because reversal recovery fires does not pass.

### Task 4: Preserve formal/selection/final gates

**Files:**
- Modify: `AGENTS.md` only after full completion

- [ ] Start a fresh 40-generation run only after the development gate.
- [ ] Run selection seed `2026073006` once only for a qualified formal run.
- [ ] Keep the original speed-4.25 condition and final seed `2026071903` isolation.
- [ ] Complete GUI/manual evidence and update `AGENTS.md` only when every original acceptance item is proven.
