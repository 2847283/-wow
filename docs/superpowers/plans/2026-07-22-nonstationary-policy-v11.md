# Nonstationary Policy v11 Plan

**Goal:** Eliminate learned raw action-0 dependence while retaining the v10 recentering fix, legacy behavior, selection isolation and all existing recovery telemetry.

**Evidence:** V10 restored route-greedy navigation and put gen4 route survival at 29.2%, but deep traces showed both neural roles repeatedly requested action `0` and waited for the 30-frame guard trigger. Recovery dependence remained 70.8–100% after ten generations. Increasing the clean bonus had already failed in a controlled v9 experiment, and the specified recovery penalty must remain 20 per event capped at 100.

## Implementation

- Set current sensor/behavior version to `nonstationary-policy-v11`; retain v10, v9 and older interfaces exactly.
- For current v11 neural controllers only, compute both requested and final masked actions over directions 1–4 whenever at least one direction is legal. The stop output is outside the v11 policy contract, not a hidden recovery override.
- Preserve action0 for all scripts, human input and v3–v10 networks.
- Apply the versioned controller flag consistently in training, evaluation, diagnostics, play and watch.
- Establish suite v9 with development seed `2026072305`, selection seed `2026072306`, and unchanged unseen final seed `2026071903`.

## Verification and training

- Complete red-green compatibility tests, full code gates and reuse the unchanged 3000-layout map evidence.
- Run fresh `navigation-runner-nonstationary-smoke-20260722-v1`, extending from 3 to 10 generations only if necessary.
- Require raw action0 to be absent by contract, fewer no-progress recovery games than v10, and route/self survival moving toward their target bands before any formal run.
- Only after development improvement, run a new 40-generation formal run and suite v9 selection once. Do not run 4.25 or final unless their existing hard conditions are met.
