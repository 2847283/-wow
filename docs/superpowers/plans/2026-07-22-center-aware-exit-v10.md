# Center-Aware Exit v10 Plan

**Goal:** Remove the wall-adjacent recentering regression introduced by v9 while preserving every v3-v9 run as read-only evidence and keeping final seed `2026071903` unseen.

**Evidence:** Suite v7 evaluated all 40 v9 generations and froze no selection. Route-greedy survival passed 0/40 because every runner was above 50%; recovery dependency passed 0/40; wall and ABAB gates passed only 1/40 each; no generation passed all navigation gates. V9 required an open neighbor even when an off-centre actor was moving back toward its current cell centre, so legal turn alignment could be masked before physical collision.

## Task 1: Version center-aware exit legality

- Add `CURRENT_SENSOR_VERSION = "center-aware-exit-v10"` and retain `CELL_EXIT_LEGALITY_SENSOR_VERSION = "cell-exit-legality-v9"` in every 11-input, tactical-target and departure-gain compatibility branch.
- For v10, require an open neighbor at the cell centre or when moving away from it, but allow an immediate physically legal step whose direction has a negative dot product with the actor's centre offset.
- Keep v9's strict open-neighbor rule and v8's immediate-collision-only rule.
- Cover all three behaviors with red-green tests.

## Task 2: Isolate suite v8

- Set suite v8 development seed `2026072303` and selection seed `2026072304`.
- Keep final seed `2026071903` unchanged and unseen.
- Verify behavior hash changes through the sensor version; keep `STATE_VERSION=9`.

## Task 3: Gate and smoke

- Run full pytest, pip check, compileall, diff check and retain the already completed 3000-layout map evidence because map code is unchanged.
- Run fresh `navigation-runner-center-aware-smoke-20260722-v1` with seed `20260722` for 3 generations, extending to 10 only if needed.
- On development seed `2026072303`, require lower chaser wall/recovery dependence than v9 without pushing runner route survival outside 25–50% in the wrong direction.

## Task 4: Train, select, and respect final isolation

- Only after development improvement, run fresh `navigation-runner-center-aware-20260722-v1` for 40 generations.
- Audit checksum, champion/final identity, genome changes, no-op and temp files.
- Run suite v8 selection once. Do not run 4.25 unless all navigation gates pass and route survival is below 25%; do not run final without frozen schema-v2 selection.
- Complete real GUI/manual validation and update `AGENTS.md` only after all acceptance items are actually verified.
