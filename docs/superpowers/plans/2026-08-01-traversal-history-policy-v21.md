# Traversal History Policy V21 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Break the previous-action half of the boundary ABAB feedback while restoring v13's proven immediate-entry directional gains.

**Architecture:** Preserve full v20 as read-only sensor v14, then introduce current sensor v15. V15 holds the final four traversal-history inputs from the moment an actor leaves a centre until it reaches any centre, but computes its first eleven values exactly like v13, including immediate `entered_from_cell` gains that flip after a boundary reversal. This changes one observation component relative to v13 and removes one component relative to rejected v20; legality, controller actions, physics, guard, fitness, training pressure, and network size remain unchanged.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, disposable development evaluator, transactional `train-safe`.

---

### Task 1: Specify history-only traversal stability

**Files:**
- Modify: `tests/test_sensors.py`
- Modify: `src/sensors.py`
- Modify: `src/game_env.py`

- [ ] **Step 1: Change the public boundary test first**

Rename the current boundary test to
`test_current_holds_traversal_history_but_keeps_immediate_entry_gains` and
require this post-bounce contract:

```python
assert before_bounce[7:11] == [0.0, 0.0, 1.0, -1.0]
assert after_bounce[7:11] == [0.0, 0.0, -1.0, 1.0]
assert before_bounce[11:15] == [0.0, 0.0, 1.0, 0.0]
assert after_bounce[11:15] == before_bounce[11:15]
```

In the same test observe v14 and require both its gains and history to remain
left-aligned after the bounce. Observe v13 and require immediate flipped gains
plus the latest rightward executed action. Keep the centre-release assertion.

- [ ] **Step 2: Run only the boundary test and verify RED**

Expected: v20 current still holds both gains and history, so the new immediate
gain assertion fails.

- [ ] **Step 3: Add the v14/v15 compatibility boundary**

In `src/sensors.py` define:

```python
CURRENT_SENSOR_VERSION = "traversal-history-policy-v15"
CELL_TRAVERSAL_SENSOR_VERSION = "cell-traversal-policy-v14"
ACTION_HISTORY_SENSOR_VERSION = "action-history-policy-v13"
```

V13-v15 are all 15 inputs. Add v14 to every tactical-target, bipolar-legality,
goal, stationary-action, and input-size compatibility tuple previously reached
through current v14.

In `GameEnv.sense`:

- pass `entered_from_cells[role]` for current v15, v13, and earlier compatible
  entry sensors;
- pass `committed_action=traversal_actions[role]` only for v14;
- build the final four traversal one-hot values for current v15 and v14;
- keep v13's final four latest-action values unchanged.

Do not change traversal state recording, movement, legal actions, or guard.

- [ ] **Step 4: Update version/size assertions and verify GREEN**

Require v15 current, v14 cell traversal, and v13 action history constants and
15-input sizes. Assert v12 remains 11 and v3 remains 7. Run sensor, environment,
and controller tests.

### Task 2: Version behavior identity and isolate suite 19

**Files:**
- Modify: `tests/test_checkpoint_io.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/evaluation_suites.py`

- [ ] **Step 1: Change behavior/suite tests first**

Require:

```python
sensor == "traversal-history-policy-v15"
SUITE_VERSION == 19
DEVELOPMENT_SEED == 2026080116
SELECTION_SEED == 2026080117
FINAL_TEST_SEED == 2026071903
```

Change the final-selection fixture and error text to suite 19 and selection
seed `2026080117`. Verify RED against v20/suite 18.

- [ ] **Step 2: Update only sensor-driven behavior identity and suite constants**

The canonical payload already contains the current sensor version and input
size; add no numeric knob. Set the suite constants above and verify GREEN plus
pairwise fingerprint isolation. Confirm the behavior hash differs from v20
`0847b3f4e966546d0a6ee91fbf74a77855bce3e4e4569e66c29dd3642bca283c`.

### Task 3: Gate and run one isolated old-network probe

**Files:**
- Create only if the probe fails:
  `reports/2026-08-01-navigation-runner-v21-probe-rejection.md`

- [ ] **Step 1: Run serial complete gates**

Run directly related pytest, full pytest, `pip check`, `compileall`, and
`git diff --check` in separate guarded processes. Stop on a supervisor native
exit.

- [ ] **Step 2: Force v16 generation 2 through v15 exactly once**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080101 --run-id navigation-runner-action-history-smoke-20260801-v1 --generation 2 --force-current-sensor evaluate-run 24
```

The CLI must use one disposable worker. Continue only if self-play and
route-greedy runner wall-event rates both remain zero and the worker returns
normally. Record survival, recovery, ABAB/blocked fields when available, and
chaser-vs-random capture. Do not retry a failed worker.

### Task 4: Fresh v21 smoke and frozen gate

**Files:**
- Create through CLI only:
  `runs/navigation-runner-traversal-history-smoke-20260801-v1/`
- Create after evaluation:
  `reports/2026-08-01-navigation-runner-v21-training-pause.md`

- [ ] **Step 1: Train a unique fresh three-generation smoke**

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080118 --fresh --run-id navigation-runner-traversal-history-smoke-20260801-v1 train-safe 3
```

Audit checksums, root/state generation agreement, champion changes,
final-equals-champion, temporary files, selection/final absence, worker retries,
and an exact seedless `train-safe 3` no-op.

- [ ] **Step 2: Evaluate formal v3 and gen0-gen2 only on suite 19 development**

Use 24 maps and seed `2026080116`. Do not use selection or final.

- [ ] **Step 3: Apply the unchanged continuation gate**

Resume seedless to ten only if one generation has self-play survival 45%-65%,
route survival 25%-50%, both blocked-30 rates zero, runner wall/ABAB at most 5%
in both matchups, runner recovery at most 25% in both, maximum recovery at most
20 frames, and random capture no more than two points below formal v3 on the
same maps. Otherwise stop at three and report rejection.

### Task 5: Preserve full objective gates

**Files:**
- Modify: `AGENTS.md` only after total completion

- [ ] If a ten-generation candidate passes the original 10% recovery gate,
  create fresh formal run `navigation-runner-traversal-history-20260801-v1`
  with seed `2026080119` and train to 40 generations.
- [ ] Run suite-19 selection seed `2026080117` once across same-generation
  joint pairs.
- [ ] Keep runner speed 4.0 unless every navigation gate passes while route
  survival is below 25%; then and only then create a fresh 4.25 branch.
- [ ] Run final seed `2026071903` exactly once only after selection freezes.
- [ ] Complete the 12-map GUI matrix and 20 human-chaser games, update reports
  and final `AGENTS.md`, and do not commit/push without user authorization.

## Self-review

- Spec coverage: v21 continues the original autonomous-navigation goal and
  does not weaken any acceptance threshold or use recovery to hide policy
  behavior.
- Causal isolation: relative to v13 only the final four history values change;
  relative to v20 immediate directional gains are restored. No reward, speed,
  opponent, horizon, guard, or physics change can explain the result.
- Compatibility: v14 and v13 retain their exact versioned observation
  contracts; older 11/7-input runs remain read-only compatible.
- Evidence fit: v20's combined forced semantics failed route survival and
  introduced a wall-event game, so training it is forbidden; v21 tests the
  smaller action-history hypothesis that the traces directly support.
- Placeholder scan: every version, path, seed, run id, command, threshold, and
  conditional outcome is explicit.
- Safety: Python remains serial; development evaluation uses one disposable
  attempt; training uses transactional generation workers; selection/final
  remain isolated and the native system fault is not described as fixed.
