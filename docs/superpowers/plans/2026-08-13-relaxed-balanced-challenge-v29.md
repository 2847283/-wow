# Relaxed Balanced Challenge v29 Implementation Plan

> **Final status (2026-08-13):** Tasks 1–3 were executed. Suite v29 evaluated all
> 176 canonical candidates but froze no selection; the closest candidate failed only
> the original 5% ABAB cap at 8.3%. At the user's request to simplify the target, that
> viewed suite was demoted to development evidence, the ABAB cap was changed to 10%,
> and an unseen suite v30 (`2026080271/72/73`) was used. Suite v30 froze gen24 and ran
> its write-once final. The authoritative outcome is
> `reports/2026-08-13-runner-balanced-challenge-v30-final.md`; the unchecked boxes
> below remain the original v29 execution plan rather than a claim about final v30.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Select a navigation-clean, still-challenging runner from the completed 40-generation formal run by relaxing only the self-play survival band from 45%-65% to 25%-50%, using a new leakage-free v29 selection/final suite.

**Architecture:** Keep training behavior, checkpoint protocol 5, speeds, navigation gates, route-greedy band, and random-runner regression unchanged. Treat the already-inspected v28 selection as development evidence, version the relaxed gate explicitly, and run selection on unseen v29 maps; final remains write-once and is allowed only after a frozen v29 selection.

**Tech Stack:** Python 3.12, pygame-ce 2.5.7, neat-python 2.0.0, pytest, PowerShell.

---

## Revised acceptance contract

- Self-play runner survival: `0.25 <= rate <= 0.50` (was `0.45..0.65`).
- Route-greedy runner survival remains `0.25..0.50`.
- Both roles blocked-30 remain exactly `0`.
- Both roles wall and ABAB event rates remain at most `0.05`.
- Both roles recovery dependency remains at most `0.10`; maximum recovery remains at most 20 frames.
- Chaser random-runner regression remains at most two percentage points from the formal-v3 baseline on the same suite.
- Manual play balance is not a release gate, per the user's earlier cancellation.
- v28 seed/results become development evidence and cannot freeze selection after this post-hoc threshold change.
- v29 selection failure stops the release path: no final and no automatic additional 40-generation run.

### Task 1: TDD the relaxed self-play band

**Files:**
- Modify: `tests/test_checkpoint_selection.py`
- Modify: `src/checkpoint_selection.py`

- [ ] **Step 1: RED - specify the new public gate boundary**

Add a test through `selection_gate_results` which asserts self-play rates `0.25` and `0.50` pass when every other metric passes, while `5/24` and `13/24` fail.

- [ ] **Step 2: Run the boundary test and verify the old 45% minimum fails**

Run: `\.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_selection.py -k relaxed_self_play`

Expected before implementation: the `0.25` case fails.

- [ ] **Step 3: GREEN - change only the self-play interval**

Use named constants:

```python
SELECTION_SELF_PLAY_SURVIVAL_MIN = 0.25
SELECTION_SELF_PLAY_SURVIVAL_MAX = 0.50
```

Use them for both the boolean check and serialized `thresholds`; do not change any navigation or regression threshold.

- [ ] **Step 4: Run checkpoint selection tests**

Run: `\.\venv\Scripts\python.exe -m pytest -q tests\test_checkpoint_selection.py`

Expected: all tests pass in an isolated process.

### Task 2: Establish unseen v29 suites and explicit gate identity

**Files:**
- Modify: `src/evaluation_suites.py`
- Modify: `tests/test_evaluation_suites.py`
- Modify: `tests/test_performance_eval.py`
- Modify: `src/checkpoint_selection.py`
- Modify: `src/performance_eval.py`

- [ ] **Step 1: RED - specify v29 constants and isolation**

```python
SUITE_VERSION = 29
DEVELOPMENT_SEED = 2026080261
SELECTION_SEED = 2026080262
FINAL_TEST_SEED = 2026080263
SELECTION_GATE_POLICY = "balanced-challenge-self-25-50-v2"
```

Assert development/selection/final are mutually disjoint and disjoint from v25-v28, demo, training, and published-final fingerprints.

- [ ] **Step 2: Run the suite tests and confirm they fail on v28 constants**

Run: `\.\venv\Scripts\python.exe -m pytest -q tests\test_evaluation_suites.py`

- [ ] **Step 3: GREEN - set v29 constants without changing map generation**

Keep `_variant_suite` unchanged. Add `selection_gate_policy` to selection diagnostics/metadata and final `selected_pair`; require the exact policy in `validate_final_selection`.

- [ ] **Step 4: Move only new diagnostics to its versioned work root**

Write v29 diagnostics to:

```text
metadata/selection-work-v29/candidate-protocol-5/seed-2026080262-maps-24/selection-diagnostics.json
```

Do not overwrite or alias the existing root v28 `metadata/selection-diagnostics.json`. Reuse identical versioned diagnostics; reject differing content.

- [ ] **Step 5: Run selection/final/suite tests**

Run each module in a separate Python process because the host has an isolated, unresolved native access-violation history.

### Task 3: Run v29 selection on the completed formal run

**Files:**
- New ignored artifacts only under `runs/runner-hof-topology-formal-20260811-v1/metadata/selection-work-v29/`
- Create `metadata/selection.json` only if all relaxed gates pass.

- [ ] **Step 1: Revalidate the formal manifest and all payload SHA-256 values**
- [ ] **Step 2: Confirm no v29 selection or final exists**
- [ ] **Step 3: Run `select-best 24` with the fixed v29 selection seed**
- [ ] **Step 4: Verify all 40 committed generations, canonical variants, source names, source hashes, suite fingerprints, and gate payloads**
- [ ] **Step 5: If no candidate passes, preserve diagnostics and do not run final**

### Task 4: One-shot final and delivery gates

**Files:**
- Create: `runs/runner-hof-topology-formal-20260811-v1/evaluations/final.json` only after frozen selection
- Create: `reports/2026-08-13-runner-balanced-challenge-v29-final.md`
- Modify: `README.md`
- Modify: `AGENTS.md`

- [ ] **Step 1: Validate selection schema v2, suite v29, protocol 5, exact gate policy, same-generation sources, and source SHA values**
- [ ] **Step 2: Run exactly one 48-map final using seed `2026080263`**
- [ ] **Step 3: Save the result regardless of outcome and never tune against it**
- [ ] **Step 4: Run pytest modules in isolated processes, pip check, compileall, and `git diff --check`**
- [ ] **Step 5: Update the report, README, and AGENTS with actual versions, commands, metrics, native-instability evidence, and Git status**

## Self-review

- Spec coverage: the only relaxed behavior target is self-play survival; every navigation and regression guard remains intact.
- Leakage boundary: v28 is explicitly development evidence; v29 uses new seeds and a new immutable work root; final remains unseen until selection freezes.
- Compatibility: training/checkpoint behavior identity is unchanged, so the completed formal run remains selectable; old runs and reports remain read-only.
- No placeholders: every conditional path states whether final is allowed, and exact paths, constants, commands, and thresholds are specified.
