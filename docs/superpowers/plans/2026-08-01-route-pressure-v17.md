# Route Pressure V17 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve v16's stable action-history navigation while giving runner genomes enough route-greedy training coverage to learn held-out escape behavior.

**Architecture:** Add a runner-specific route-greedy map-count boundary set to all three training topologies, while leaving self-play, Hall of Fame, stationary, seeded-random, rewards, speeds, sensors, physics, and NavigationGuard unchanged. Expose the route bucket separately in evaluator diagnostics, include the new count in `behavior_config_sha256`, and isolate the experiment behind suite 15 development/selection seeds and a unique fresh run.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, transactional `train-safe`.

---

### Task 1: Specify route-greedy coverage through the evaluator interface

**Files:**
- Modify: `tests/test_neat_evaluator.py`
- Modify: `config/game_config.py`
- Modify: `src/neat_evaluator.py`

- [ ] **Step 1: Write one failing public evaluator test**

Add this behavior test beside the existing scripted-opponent tests:

```python
def test_runner_route_greedy_pressure_covers_each_training_topology():
    cfg = _make_cfg()
    mazes = make_maze_set(3, seed=39)
    chasers = _fresh_genomes(cfg, 1)
    runners = _fresh_genomes(cfg, 2)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_counts["route_greedy_chaser"] == (
        len(runners) * len(mazes)
    )
```

- [ ] **Step 2: Run the test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py::test_runner_route_greedy_pressure_covers_each_training_topology
```

Expected: fail because `route_greedy_chaser` is not yet an exposed source.

- [ ] **Step 3: Implement the minimum coverage boundary**

Define `RUNNER_ROUTE_GREEDY_EVAL_MAZES = 3` in `config/game_config.py`. In `SelfPlayEvaluator`, initialize/reset a `route_greedy_chaser` counter, build route maps with:

```python
route_count = min(RUNNER_ROUTE_GREEDY_EVAL_MAZES, len(self.mazes))
route_mazes = [
    self._rotating_maze(SCRIPT_BASELINE_EVAL_MAZES + offset)
    for offset in range(route_count)
]
```

Evaluate every runner against `route_greedy_action` on `route_mazes` using source `route_greedy_chaser`. Keep stationary chaser coverage at one map and choose the seeded-random map after the stationary and route ranges. Do not change outcome scores or navigation penalties.

- [ ] **Step 4: Update the existing source-count test and verify GREEN**

The two-maze test must assert:

```python
assert evaluator.last_evaluation_counts["stationary_runner"] == len(runners)
assert evaluator.last_evaluation_counts["script"] == len(chasers)
assert evaluator.last_evaluation_counts["route_greedy_chaser"] == (
    len(runners) * len(mazes)
)
assert evaluator.last_evaluation_counts["seeded_random"] == len(chasers)
```

Run:

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py
```

Expected: all evaluator tests pass.

### Task 2: Make route pressure part of resume compatibility

**Files:**
- Modify: `tests/test_checkpoint_io.py`
- Modify: `src/behavior_config.py`

- [ ] **Step 1: Add a failing behavior-payload assertion**

Extend `test_behavior_config_hash_covers_navigation_rewards_and_versions` with:

```python
assert payload["training"]["runner_route_greedy_eval_mazes"] == 3
```

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_io.py::test_behavior_config_hash_covers_navigation_rewards_and_versions
```

Expected: fail because the new training boundary is absent from the canonical payload.

- [ ] **Step 3: Add the new field and verify GREEN**

Import `RUNNER_ROUTE_GREEDY_EVAL_MAZES` and add:

```python
"runner_route_greedy_eval_mazes": RUNNER_ROUTE_GREEDY_EVAL_MAZES,
```

under `payload["training"]`. Rerun the single test and expect PASS. Confirm the resulting behavior hash differs from v16's `80df0c77c513c50388f3e59411f19e18f7c5680587e6c92421e368801c781cfb`.

### Task 3: Isolate v17 development and selection suites

**Files:**
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/evaluation_suites.py`

- [ ] **Step 1: Change the suite-contract test first**

Rename the suite test to v15 and require:

```python
assert SUITE_VERSION == 15
assert DEVELOPMENT_SEED == 2026080103
assert SELECTION_SEED == 2026080104
assert FINAL_TEST_SEED == 2026071903
```

Update the final-report validation fixture to suite version 15 and selection seed `2026080104`.

- [ ] **Step 2: Run the focused tests and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_evaluation_suites.py tests\test_performance_eval.py
```

Expected: fail against suite 14 constants.

- [ ] **Step 3: Update only development/selection isolation constants**

Set:

```python
SUITE_VERSION = 15
DEVELOPMENT_SEED = 2026080103
SELECTION_SEED = 2026080104
FINAL_TEST_SEED = 2026071903
```

Rerun the focused tests and expect PASS. The final seed remains unseen and unchanged.

### Task 4: Verify code and run the fresh three-generation falsification

**Files:**
- Create: `runs/navigation-runner-route-pressure-smoke-20260801-v1/`
- Create: `reports/diagnostics/2026-08-01-navigation-v17-closest-seed2026080103.json` only for the closest committed generation
- Create: `reports/2026-08-01-navigation-runner-v17-training-pause.md` if the experiment stops before formal training

- [ ] **Step 1: Run focused and full gates**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py tests\test_checkpoint_io.py tests\test_evaluation_suites.py tests\test_performance_eval.py
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

Expected: all tests and checks pass.

- [ ] **Step 2: Create a unique fresh run**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080105 --fresh --run-id navigation-runner-route-pressure-smoke-20260801-v1 train-safe 3
```

Expected: three atomic committed generations with sensor `action-history-policy-v13`, the new behavior hash, no checksum failures, distinct genome hashes, final hashes equal champion hashes, no temporary files, and a repeated `train-safe 3` no-op.

- [ ] **Step 3: Evaluate all three generations only on development seed `2026080103`**

First evaluate the formal v3 generation 31 baseline on the same development suite:

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080103 --run-id formal-20260716-v3 --generation 31 evaluate-run 24
```

Then run all three candidate generations:

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080103 --run-id navigation-runner-route-pressure-smoke-20260801-v1 --generation 0 evaluate-run 24
.\venv\Scripts\python.exe .\main.py --seed 2026080103 --run-id navigation-runner-route-pressure-smoke-20260801-v1 --generation 1 evaluate-run 24
.\venv\Scripts\python.exe .\main.py --seed 2026080103 --run-id navigation-runner-route-pressure-smoke-20260801-v1 --generation 2 evaluate-run 24
```

Do not use selection seed `2026080104`.

- [ ] **Step 4: Apply the predeclared continuation gate**

Continue the smoke to ten generations only if at least one of gen0-gen2 has all of:

- self-play runner survival 45%-65%;
- route-greedy runner survival 25%-50%;
- zero blocked-30 games;
- runner wall and ABAB event rates at most 5% in both matchups;
- runner recovery dependency at most 25% in both matchups;
- chaser-vs-random capture no more than two percentage points below formal v3 generation 31 on the same suite-15 development maps.

If no generation meets this relaxed development continuation gate, stop v17 after three generations and record the failure. If one meets it, resume without a seed to ten generations, evaluate every newly committed generation on development seed `2026080103`, and require the original exact navigation thresholds before any formal run.

## Self-review

- Spec coverage: route-greedy remains present and gains topology coverage; self-play, Hall of Fame, stationary, seeded-random, speeds, navigation penalties, action history, legacy loading, selection isolation, and final isolation remain intact.
- Tradeoff control: only opponent coverage changes, so survival improvement cannot be attributed to reward, speed, sensor, guard, or physics changes.
- Placeholder scan: every artifact path, seed, run id, test, and command is explicit; the diagnostic filename is stable while its JSON records the selected generation.
- Type consistency: all map counts are integers, `route_greedy_chaser` is an evaluator source key, and suite 15 seeds are integers distinct from suite 14 and the unchanged final suite.
- Repository policy: no commit or push is included because the user has not requested publication.
