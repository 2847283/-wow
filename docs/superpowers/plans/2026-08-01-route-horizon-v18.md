# Route Horizon V18 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let runner genomes receive a real 900-frame win signal against route-greedy chasers without changing the 450-frame budget of any other training matchup.

**Architecture:** Parameterize the evaluator episode horizon while preserving `GameEnv` as the sole owner of the 900-frame win condition. Keep current self-play, Hall of Fame, stationary, and seeded-random episodes at `TRAINING_FRAME_LIMIT=450`; pass `MAX_FRAMES_PER_EPISODE=900` only to the existing `route_greedy_chaser` bucket. Expose the applied horizons for diagnostics, include the route horizon in the behavior compatibility hash, and isolate the experiment behind suite 16 and a unique fresh run.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, transactional `train-safe`.

---

### Task 1: Specify a parameterized episode horizon

**Files:**
- Modify: `tests/test_neat_evaluator.py`
- Modify: `src/neat_evaluator.py`

- [ ] **Step 1: Write one failing outcome test**

Import `stationary_action` and add:

```python
def test_full_horizon_episode_reaches_real_runner_win():
    cfg = _make_cfg()
    maze = make_maze_set(1, seed=40)[0]
    evaluator = SelfPlayEvaluator([maze], cfg)

    truncated = evaluator._run_actors(
        stationary_action,
        stationary_action,
        maze,
        frame_limit=450,
    )
    full = evaluator._run_actors(
        stationary_action,
        stationary_action,
        maze,
        frame_limit=MAX_FRAMES_PER_EPISODE,
    )

    assert truncated.winner == "truncated"
    assert truncated.frame == 450
    assert full.winner == "runner"
    assert full.frame == MAX_FRAMES_PER_EPISODE
```

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py::test_full_horizon_episode_reaches_real_runner_win
```

Expected: fail because `_run_actors` does not accept `frame_limit`.

- [ ] **Step 3: Parameterize only the existing cutoff**

Change the signature and cutoff check to:

```python
def _run_actors(
        self,
        chaser_actor: Actor,
        runner_actor: Actor,
        maze,
        *,
        frame_limit: int = TRAINING_FRAME_LIMIT,
        ) -> EpisodeOutcome:
    # Existing loop and environment step remain unchanged.
    if not env.done and env.frame >= frame_limit:
        result = type(result)(True, None, env.frame)
        break
```

`GameEnv.step` must remain unchanged, so frame 900 continues to return the real
`winner="runner"` before the evaluator cutoff branch runs.

- [ ] **Step 4: Rerun the single test and verify GREEN**

Expected: the 450-frame episode is truncated and the 900-frame episode is a real runner win.

### Task 2: Apply the full horizon only to route-greedy training

**Files:**
- Modify: `config/game_config.py`
- Modify: `tests/test_neat_evaluator.py`
- Modify: `src/neat_evaluator.py`

- [ ] **Step 1: Write a failing evaluator-protocol test**

Add:

```python
def test_only_route_greedy_training_uses_full_match_horizon():
    cfg = _make_cfg()
    mazes = make_maze_set(1, seed=41)
    chasers = _fresh_genomes(cfg, 1)
    runners = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_frame_limits["current"] == {450}
    assert evaluator.last_evaluation_frame_limits["script"] == {450}
    assert evaluator.last_evaluation_frame_limits["stationary_runner"] == {450}
    assert evaluator.last_evaluation_frame_limits["seeded_random"] == {450}
    assert evaluator.last_evaluation_frame_limits["route_greedy_chaser"] == {
        MAX_FRAMES_PER_EPISODE
    }
```

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py::test_only_route_greedy_training_uses_full_match_horizon
```

Expected: fail because the public horizon diagnostic does not exist.

- [ ] **Step 3: Add the route horizon boundary and diagnostic**

In `config/game_config.py` define:

```python
RUNNER_ROUTE_GREEDY_FRAME_LIMIT = MAX_FRAMES_PER_EPISODE
```

Initialize and reset `last_evaluation_frame_limits` with the same source keys as
`last_evaluation_counts`, each mapped to an empty set. Add a keyword argument to
the nested `play` function:

```python
frame_limit: int = TRAINING_FRAME_LIMIT,
```

For every episode, record the value and pass it through:

```python
self.last_evaluation_frame_limits[source].add(frame_limit)
outcome = self._run_actors(
    actual_chaser_actor,
    actual_runner_actor,
    maze,
    frame_limit=frame_limit,
)
```

Only the route call receives:

```python
frame_limit=RUNNER_ROUTE_GREEDY_FRAME_LIMIT,
```

- [ ] **Step 4: Run all evaluator tests and verify GREEN**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py
```

Expected: all evaluator tests pass; only `route_greedy_chaser` reports 900.

### Task 3: Make the route horizon resume-incompatible

**Files:**
- Modify: `tests/test_checkpoint_io.py`
- Modify: `src/behavior_config.py`

- [ ] **Step 1: Add one failing payload assertion**

Extend `test_behavior_config_hash_covers_navigation_rewards_and_versions`:

```python
assert payload["training"]["runner_route_greedy_frame_limit"] == 900
```

- [ ] **Step 2: Run the single test and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_io.py::test_behavior_config_hash_covers_navigation_rewards_and_versions
```

Expected: fail because the full route horizon is absent from the behavior payload.

- [ ] **Step 3: Add the canonical field and verify GREEN**

Import `RUNNER_ROUTE_GREEDY_FRAME_LIMIT` and add:

```python
"runner_route_greedy_frame_limit": RUNNER_ROUTE_GREEDY_FRAME_LIMIT,
```

under `payload["training"]`. Rerun the single test and confirm the behavior hash differs from v17's `1150b116992eac0dbe568dbc552add36dd7da2ac7caa478db9555dacb6f06e8c`.

### Task 4: Isolate v18 evaluation data

**Files:**
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/evaluation_suites.py`

- [ ] **Step 1: Change the suite-contract test first**

Require:

```python
assert SUITE_VERSION == 16
assert DEVELOPMENT_SEED == 2026080106
assert SELECTION_SEED == 2026080107
assert FINAL_TEST_SEED == 2026071903
```

Change the final-selection fixture and expected error text to suite 16 and selection seed `2026080107`.

- [ ] **Step 2: Run focused tests and verify RED**

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_evaluation_suites.py tests\test_performance_eval.py
```

Expected: fail against suite 15 constants.

- [ ] **Step 3: Update only development and selection isolation**

Set:

```python
SUITE_VERSION = 16
DEVELOPMENT_SEED = 2026080106
SELECTION_SEED = 2026080107
FINAL_TEST_SEED = 2026071903
```

Rerun the focused tests. Confirm development, selection, training, and final fingerprints remain pairwise disjoint. Do not evaluate the selection or final suites.

### Task 5: Run gates and a fresh three-generation falsification

**Files:**
- Create after explicit user approval: `runs/navigation-runner-route-horizon-smoke-20260801-v1/`
- Create after development evaluation: `reports/2026-08-01-navigation-runner-v18-training-pause.md`

- [ ] **Step 1: Run direct and full gates in isolated Python processes**

Run each command separately. If any command terminates natively without a Python
traceback, stop immediately, preserve the output, and do not retry automatically.

```powershell
.\venv\Scripts\python.exe -m pytest -q tests\test_neat_evaluator.py tests\test_checkpoint_io.py tests\test_evaluation_suites.py tests\test_performance_eval.py
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

Expected: all gates pass with no native popup.

- [ ] **Step 2: Create the unique fresh smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080108 --fresh --run-id navigation-runner-route-horizon-smoke-20260801-v1 train-safe 3
```

Expected: three committed generations with the v18 behavior hash, checksum-complete files, distinct chaser and runner champion hashes, final hashes equal champion hashes, no temporary files, and a repeated seedless `train-safe 3` no-op.

- [ ] **Step 3: Establish the suite-16 random baseline**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080106 --run-id formal-20260716-v3 --generation 31 evaluate-run 24
```

- [ ] **Step 4: Evaluate every smoke generation only on development data**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080106 --run-id navigation-runner-route-horizon-smoke-20260801-v1 --generation 0 evaluate-run 24
.\venv\Scripts\python.exe .\main.py --seed 2026080106 --run-id navigation-runner-route-horizon-smoke-20260801-v1 --generation 1 evaluate-run 24
.\venv\Scripts\python.exe .\main.py --seed 2026080106 --run-id navigation-runner-route-horizon-smoke-20260801-v1 --generation 2 evaluate-run 24
```

- [ ] **Step 5: Apply the exact continuation rule**

Resume without a seed to ten generations only if at least one smoke generation has:

- self-play runner survival between 45% and 65%;
- route-greedy runner survival between 25% and 50%;
- zero blocked-30 games;
- runner wall and ABAB event rates at most 5% in both matchups;
- runner recovery dependency at most 25% in both matchups;
- chaser-vs-random capture no more than two percentage points below formal v3 generation 31 on the same suite-16 development maps.

If none passes, stop at three generations and record v18 as rejected. If one
passes, resume the same run without a seed to ten generations, evaluate gen3-gen9
on development seed `2026080106`, and require the original exact 10% recovery
gate before any formal training.

## Self-review

- Spec coverage: the route matchup keeps the original real game win condition; all non-route training budgets, rewards, speeds, navigation semantics, sensors, legacy loading, and dataset isolation remain unchanged.
- Tradeoff control: compute cost increases only for route episodes that survive beyond frame 450; no artificial victory or extra reward is introduced.
- Test quality: the first tracer test proves real outcomes at both horizons; the second proves the evaluator applies 900 only to the intended bucket.
- Placeholder scan: every file, test, seed, run id, command, threshold, and artifact path is explicit.
- Type consistency: frame limits are integers; horizon diagnostics are `dict[str, set[int]]`; route count remains three; suite constants remain integers.
- Safety: no Python command from this plan was executed while responding to the latest native crash. A new native exit stops execution rather than triggering an automatic diagnostic retry.
- Repository policy: no commit or push is included because the user has not requested publication.
