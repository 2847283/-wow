# V15 Development Gate Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Determine from held-out development evidence whether the completed v15 ten-generation smoke justifies a new fresh 40-generation run, without consuming selection or final data.

**Architecture:** Treat every committed generation as an immutable same-generation chaser/runner bundle. Evaluate gen3-gen9 on suite-v13 development seed `2026073007`, rank only by the published behavioral gates, and deep-trace the closest candidate to distinguish autonomous navigation from guard-assisted survival. If the evidence fails, preserve the run and change behavior only through a new TDD/versioned experiment.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7 headless environment, neat-python 2.0.0, pytest, transactional run manifests, PowerShell.

---

### Task 1: Evaluate the remaining committed v15 generations

**Files:**
- Read: `runs/navigation-runner-balanced-bipolar-smoke-20260730-v1/manifest.json`
- Read: `src/performance_eval.py`
- Read: `src/evaluation_suites.py`
- Modify: `reports/2026-07-30-navigation-runner-v15-training-pause.md`

- [ ] **Step 1: Verify the immutable input boundary**

Run:

```powershell
$m = Get-Content runs\navigation-runner-balanced-bipolar-smoke-20260730-v1\manifest.json -Raw -Encoding UTF8 | ConvertFrom-Json
$m | Select-Object generation,next_generation,seed,sensor_version,behavior_config_sha256
```

Expected: `generation=9`, `next_generation=10`, seed `20260730`, sensor `balanced-bipolar-policy-v12`, hash `12476ce224c6db43dda9a9d82774e2281e028313356fd9f6382daa13c8c50a1b`.

- [ ] **Step 2: Evaluate gen3 through gen9 on development data**

Run once per committed generation:

```powershell
.\venv\Scripts\python.exe .\main.py --run-id navigation-runner-balanced-bipolar-smoke-20260730-v1 --generation <GEN> evaluate-run 24
```

Expected: five matchup summaries per generation. Record self-play survival, route-greedy survival, both neural recovery rates, wall/ABAB event rates, and chaser-vs-random capture. Do not run `select-best` or `evaluate-final`.

- [ ] **Step 3: Compare against the actual gate, not training fitness**

Required simultaneous bands:

```text
self-play runner survival: 45%-65%
route-greedy runner survival: 25%-50%
wall and ABAB event rates: <=5%
both neural recovery dependency rates: <=10%
max recovery duration: <=20 frames
chaser-vs-random capture: no more than 2 percentage points below formal-v3 on the same future selection set
```

Expected: identify the closest generation and every failed dimension. A survival-only pass is a failure.

### Task 2: Deep-trace the closest development candidate

**Files:**
- Read: `tools/diagnose_navigation.py`
- Create: `reports/diagnostics/2026-08-01-navigation-v15-gen<GEN>-seed2026073007.json`
- Modify: `reports/2026-07-30-navigation-runner-v15-training-pause.md`

- [ ] **Step 1: Generate one bounded trace report**

Run:

```powershell
.\venv\Scripts\python.exe -m tools.diagnose_navigation --candidate-run .\runs\navigation-runner-balanced-bipolar-smoke-20260730-v1 --generation <GEN> --baseline-run .\runs\formal-20260716-v3 --seed 2026073007 --maze-count 24 --output .\reports\diagnostics\2026-08-01-navigation-v15-gen<GEN>-seed2026073007.json
```

Expected: raw/controller/final actions remain separately observable; recovery reasons, ABAB, same-cell oscillation, route progress, and bounded examples are present.

- [ ] **Step 2: Decide whether survival is autonomous**

Pass only if the trace corroborates the aggregate metrics: low guard-game count, no hidden raw-action override, no repeated 30-frame blocked episode, and no migration from same-cell oscillation to cell-level ABAB.

### Task 3: Choose the next experiment boundary

**Files:**
- Modify only if evidence requires a behavior change: `config/game_config.py`, `src/sensors.py`, `src/game_env.py`, `src/neat_evaluator.py`, or `src/navigation_guard.py`
- Test corresponding public behavior in: `tests/test_sensors.py`, `tests/test_game_env.py`, `tests/test_neat_evaluator.py`, `tests/test_navigation_guard.py`
- Modify: `src/evaluation_suites.py`
- Create: `docs/superpowers/plans/2026-08-01-<experiment>.md`

- [ ] **Step 1: If v15 lacks a credible trend, write one failing public-behavior test**

Expected: one RED test isolates the evidenced failure. Do not change speed, selection data, final data, or existing runs.

- [ ] **Step 2: Implement the smallest behavior change and return GREEN**

Expected: relevant tests pass, old v3-v11 read-only semantics remain versioned, and `behavior_config_sha256` changes.

- [ ] **Step 3: Run full gates**

```powershell
.\venv\Scripts\python.exe -m pytest -q
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m compileall -q main.py config src tests tools
git diff --check
```

Expected: all commands pass.

- [ ] **Step 4: Start a new unique fresh smoke only after GREEN**

```powershell
.\venv\Scripts\python.exe .\main.py --seed <NEW_SEED> --fresh --run-id <NEW_UNIQUE_RUN_ID> train-safe 3
```

Expected: never overwrite or resume a run across behavior hashes.

### Task 4: Scale only after development proof

**Files:**
- Create only after a passing development trend: a new `runs/<unique-formal-run-id>/`
- Modify: `reports/2026-07-30-navigation-runner-v15-training-pause.md`

- [ ] **Step 1: Run a fresh 40-generation formal training only if Tasks 1-2 justify it**

Expected: unique run id, explicit `--fresh`, new seed, transaction audit, no selection exposure during training.

- [ ] **Step 2: Run suite-v13 selection once only after the formal run**

```powershell
.\venv\Scripts\python.exe .\main.py --run-id <FORMAL_RUN_ID> select-best 24
```

Expected: selection seed `2026073008` is consumed exactly once; a failed run writes diagnostics only.

- [ ] **Step 3: Preserve the final boundary**

Expected: do not run final seed `2026071903` unless schema-v2 selection freezes a passed same-generation pair. Do not start speed 4.25 unless navigation gates pass while route survival is below 25%.

## Self-review

- Spec coverage: remaining development evidence, autonomous-navigation diagnosis, TDD fallback, fresh formal training, one-shot selection, speed gate, and final isolation are all mapped.
- Placeholder scan: `<GEN>`, `<NEW_SEED>`, and run-id markers are command parameters selected from prior task evidence, not unspecified implementation work.
- Type consistency: generation is an integer; run ids are immutable directory names; all evaluated bundles remain same-generation chaser/runner pairs.
