# Random Pressure V19 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restore chaser-vs-random pressure by evaluating every chaser against a deterministic random runner on all three available training topologies.

**Architecture:** Add a chaser-specific seeded-random map-count boundary set to three while preserving v18's route-only 900-frame horizon and every other training budget, reward, speed, sensor, physics, and NavigationGuard rule. Build the random map list after the stationary and route ranges, reuse one deterministically seeded policy stream per chaser across those maps, include the count in `behavior_config_sha256`, and isolate the experiment behind suite 17 and a unique fresh run.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, transactional `train-safe`.

---

### Task 1: Specify seeded-random topology coverage

**Files:**
- Modify: `tests/test_neat_evaluator.py`
- Modify: `config/game_config.py`
- Modify: `src/neat_evaluator.py`

- [ ] **Step 1: Write one failing public evaluator test**

Add beside the existing route-coverage test:

```python
def test_chaser_seeded_random_pressure_covers_each_training_topology():
    cfg = _make_cfg()
    mazes = make_maze_set(3, seed=42)
    chasers = _fresh_genomes(cfg, 2)
    runners = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_counts["seeded_random"] == (
        len(chasers) * len(mazes)
    )
    assert evaluator.last_evaluation_frame_limits["seeded_random"] == {450}
```

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -c "import faulthandler,main,pytest; faulthandler.enable(); main._suppress_windows_crash_dialogs(); raise SystemExit(pytest.main(['-q','tests/test_neat_evaluator.py::test_chaser_seeded_random_pressure_covers_each_training_topology']))"
```

Expected: fail because seeded-random currently runs once per chaser.

- [ ] **Step 3: Implement only the random map-count boundary**

Define in `config/game_config.py`:

```python
CHASER_SEEDED_RANDOM_EVAL_MAZES = 3
```

Import it in `src/neat_evaluator.py`. Replace the single `random_maze` with:

```python
random_count = min(
    CHASER_SEEDED_RANDOM_EVAL_MAZES,
    len(self.mazes),
)
random_mazes = [
    self._rotating_maze(
        SCRIPT_BASELINE_EVAL_MAZES + route_count + offset,
    )
    for offset in range(random_count)
]
```

Pass `random_mazes` to the existing `play` call. Keep one
`SeededRandomPolicy((generation + 1) * 1_000_003 + index)` per chaser and keep
the default 450-frame horizon.

- [ ] **Step 4: Update the existing source-count contract and verify GREEN**

In the two-maze source-count test require:

```python
assert evaluator.last_evaluation_counts["seeded_random"] == (
    len(chasers) * len(mazes)
)
```

Run all evaluator tests with the guarded command. Expected: every evaluator test passes and the route-only horizon test remains unchanged.

### Task 2: Make random coverage resume-incompatible

**Files:**
- Modify: `tests/test_checkpoint_io.py`
- Modify: `src/behavior_config.py`

- [ ] **Step 1: Add one failing behavior-payload assertion**

Extend `test_behavior_config_hash_covers_navigation_rewards_and_versions`:

```python
assert payload["training"]["chaser_seeded_random_eval_mazes"] == 3
```

- [ ] **Step 2: Run the single test and verify RED**

Use the guarded pytest command for that test. Expected: fail because the new
count is absent from the canonical payload.

- [ ] **Step 3: Add the canonical field and verify GREEN**

Import `CHASER_SEEDED_RANDOM_EVAL_MAZES` and add under `payload["training"]`:

```python
"chaser_seeded_random_eval_mazes": CHASER_SEEDED_RANDOM_EVAL_MAZES,
```

Rerun the single test and confirm the behavior hash differs from v18's
`b271998c1377cccd63e36d69539a7f86c6a88a633b878a2fba7df9f898c26eba`.

### Task 3: Isolate v19 development and selection

**Files:**
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/evaluation_suites.py`

- [ ] **Step 1: Change the suite-contract test first**

Require:

```python
assert SUITE_VERSION == 17
assert DEVELOPMENT_SEED == 2026080109
assert SELECTION_SEED == 2026080110
assert FINAL_TEST_SEED == 2026071903
```

Change the final-selection fixture and expected error text to suite 17 and
selection seed `2026080110`.

- [ ] **Step 2: Run focused tests and verify RED**

Use the guarded pytest command for `tests/test_evaluation_suites.py` and
`tests/test_performance_eval.py`. Expected: fail against suite 16 constants.

- [ ] **Step 3: Update only development and selection isolation**

Set:

```python
SUITE_VERSION = 17
DEVELOPMENT_SEED = 2026080109
SELECTION_SEED = 2026080110
FINAL_TEST_SEED = 2026071903
```

Rerun the focused tests. Confirm training, development, selection, and final
fingerprints remain pairwise disjoint. Do not evaluate selection or final.

### Task 4: Run gates and the fresh v19 falsification

**Files:**
- Create: `runs/navigation-runner-random-pressure-smoke-20260801-v1/`
- Create after evaluation: `reports/2026-08-01-navigation-runner-v19-training-pause.md`

- [ ] **Step 1: Run Python gates strictly serially**

Run direct pytest, full pytest, pip check, and compileall as separate guarded
Python processes, followed by `git diff --check`. A Python exit without a normal
traceback stops the experiment immediately and is not automatically retried.

Expected: all gates pass with no native popup.

- [ ] **Step 2: Create the unique fresh smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080111 --fresh --run-id navigation-runner-random-pressure-smoke-20260801-v1 train-safe 3
```

Expected: three committed generations with the v19 behavior hash. Audit every
checksum, both populations' champion changes, final-equals-champion hashes,
temporary files, root/state generation agreement, and a repeated seedless
`train-safe 3` no-op. Preserve and report every isolated worker retry.

- [ ] **Step 3: Establish the suite-17 formal baseline**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080109 --run-id formal-20260716-v3 --generation 31 evaluate-run 24
```

- [ ] **Step 4: Evaluate all smoke generations only on development data**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080109 --run-id navigation-runner-random-pressure-smoke-20260801-v1 --generation 0 evaluate-run 24
.\venv\Scripts\python.exe .\main.py --seed 2026080109 --run-id navigation-runner-random-pressure-smoke-20260801-v1 --generation 1 evaluate-run 24
.\venv\Scripts\python.exe .\main.py --seed 2026080109 --run-id navigation-runner-random-pressure-smoke-20260801-v1 --generation 2 evaluate-run 24
```

- [ ] **Step 5: Apply the predeclared continuation gate**

Resume without a seed to ten generations only if at least one generation has:

- self-play runner survival between 45% and 65%;
- route-greedy runner survival between 25% and 50%;
- zero blocked-30 games;
- runner wall and ABAB event rates at most 5% in both matchups;
- runner recovery dependency at most 25% in both matchups;
- chaser-vs-random capture no more than two percentage points below formal v3
  generation 31 on the same suite-17 development maps.

If none passes, stop at three generations and record v19 as rejected. If one
passes, resume the same run without a seed to ten generations, evaluate gen3-gen9
on development seed `2026080109`, and require the original exact 10% recovery
gate before formal training.

## Self-review

- Spec coverage: v19 directly strengthens the required random-regression opponent while retaining self-play, Hall of Fame, stationary, route-greedy, route 900-frame semantics, action history, and all navigation diagnostics.
- Tradeoff control: only chaser random topology count changes; no reward, speed, sensor, guard, physics, or final-test change can explain the outcome.
- Test quality: the tracer test observes both game count and unchanged 450-frame protocol through evaluator diagnostics.
- Placeholder scan: every path, symbol, seed, run id, command, threshold, and artifact is explicit.
- Type consistency: map counts and seeds are integers; evaluator counts remain integers; frame-limit diagnostics remain `dict[str, set[int]]`.
- Safety: guarded Python processes run serially; native exits stop the experiment; transactional worker retries remain visible and preserve only committed generations.
- Repository policy: no commit or push is included because the user has not requested publication.
