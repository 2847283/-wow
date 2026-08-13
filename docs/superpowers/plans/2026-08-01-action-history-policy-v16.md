# Action History Policy V16 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove the same-cell P-Q-P-Q state ambiguity without overriding neural actions by adding the previous executed direction to the current observation.

**Architecture:** `GameEnv` owns the previous final action for each role because it alone knows the action actually applied after masking and recovery. The new current sensor appends a four-value U/D/L/R one-hot vector to v15's 11 inputs, producing 15 inputs; v3 stays 7 and v4-v12 stay 11, with the controller's existing input padding adapting old observations to the new network interface. No stabilizer or new recovery trigger changes final actions.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, transactional `train-safe`.

---

### Task 1: Specify the versioned observation contract

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `src/sensors.py`

- [ ] **Step 1: Write one failing public observation test**

Add a test that constructs a real `GameEnv`, asserts current observation length 15 and last four values `[0, 0, 0, 0]`, executes chaser action right, then asserts `[0, 0, 0, 1]`. In the same test assert `balanced-bipolar-policy-v12` remains length 11 and `runner-escape-wall-v3` remains length 7.

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py::test_current_observation_exposes_previous_executed_direction
```

Expected: failure because current still has 11 inputs and no action-history features.

- [ ] **Step 3: Implement only sensor version and sizes**

Define:

```python
CURRENT_SENSOR_VERSION = "action-history-policy-v13"
BALANCED_BIPOLAR_SENSOR_VERSION = "balanced-bipolar-policy-v12"
```

Return 15 only for current, 11 for v4-v12, and 7 for v1/v3. Keep current's first 11 values identical to v12.

### Task 2: Record and expose executed action history

**Files:**
- Modify: `src/game_env.py`
- Modify: `tests/test_game_env.py`
- Modify: `tests/test_sensors.py`

- [ ] **Step 1: Add a failing reset/guard test**

Through `GameEnv.step`, assert `last_actions` records the final guarded action rather than the raw request and resets to action 0 on `reset()`.

- [ ] **Step 2: Run the focused tests and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py::test_current_observation_exposes_previous_executed_direction tests\test_game_env.py::test_action_history_records_executed_guarded_action_and_resets
```

Expected: failure because `last_actions` is absent.

- [ ] **Step 3: Implement the minimum state flow**

Initialize `last_actions = {"chaser": 0, "runner": 0}` in `reset()`, update it from `chaser_action` and `runner_action` after guard resolution in `step()`, and append:

```python
[1.0 if previous_action == action else 0.0 for action in (1, 2, 3, 4)]
```

only for `action-history-policy-v13`.

### Task 3: Preserve old networks and update the current NEAT boundary

**Files:**
- Modify: `config/neat_config.txt`
- Modify: `config/neat_config_small.txt`
- Modify: `tests/test_controller.py`
- Modify: `tests/test_neat_evaluator.py`
- Modify: `tests/test_checkpoint_io.py`

- [ ] **Step 1: Add compatibility assertions**

Assert the current configs have 15 inputs, old 7- and 11-value observations are zero-padded to 15, v11 still disallows stop, and v12/v13 allow stop.

- [ ] **Step 2: Update both configs to `num_inputs = 15` and run focused tests**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_sensors.py tests\test_game_env.py tests\test_controller.py tests\test_neat_evaluator.py tests\test_performance_eval.py tests\test_checkpoint_io.py
```

Expected: all focused tests pass; old manifests load read-only but cannot resume because sensor/config/behavior identity changed.

### Task 4: Isolate the experiment and run gates

**Files:**
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `reports/2026-07-30-navigation-runner-v15-training-pause.md`

- [ ] **Step 1: Set the isolated suite constants**

```python
SUITE_VERSION = 14
DEVELOPMENT_SEED = 2026080101
SELECTION_SEED = 2026080102
FINAL_TEST_SEED = 2026071903
```

- [ ] **Step 2: Run full gates**

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

Expected: all pass and `behavior_config_sha256` differs from v15's `12476ce224c6db43dda9a9d82774e2281e028313356fd9f6382daa13c8c50a1b`.

### Task 5: Train and falsify v16 at small scale

**Files:**
- Create: `runs/navigation-runner-action-history-smoke-20260801-v1/`
- Create: `reports/diagnostics/2026-08-01-navigation-v16-gen<GEN>-seed2026080101.json` only for the closest committed generation
- Modify: `reports/2026-07-30-navigation-runner-v15-training-pause.md`

- [ ] **Step 1: Run a unique fresh three-generation smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 20260801 --fresh --run-id navigation-runner-action-history-smoke-20260801-v1 train-safe 3
```

- [ ] **Step 2: Audit checksums, genome changes, final=champion, temporary files, and no-op**

Expected: three committed generations, no checksum errors, both populations change, no temporary files, and `train-safe 3` changes no file hashes.

- [ ] **Step 3: Evaluate gen0-gen2 on development seed `2026080101`**

Expected: continue to 10 only if same-cell oscillation/recovery decreases without losing both survival matchups or chaser-vs-random pressure. Do not use selection seed `2026080102`.

## Self-review

- Spec coverage: no action override, raw diagnostics preserved, old-version loading, network compatibility, suite isolation, fresh training, and behavior gates are covered.
- Placeholder scan: `<GEN>` is selected from completed development metrics before creating the one diagnostic artifact; no implementation step is unspecified.
- Type consistency: `last_actions` values are action integers 0-4; appended history order is U/D/L/R and observation sizes are 15/current, 11/v4-v12, 7/legacy.
