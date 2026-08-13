# Navigation / Runner v21 training pause (2026-08-01)

## Conclusion

V21 (`traversal-history-policy-v15`) passed its isolated pre-training wall
safety probe and completed a fresh three-generation transactional smoke run.
All workers exited normally and no retry was reported. None of generations
0-2 passed the unchanged suite-19 development continuation gate, so the run
was deliberately stopped at three generations instead of being extended to
10 or 40 generations.

The usable frozen model remains `formal-20260716-v3` generation 31. V21 has no
selection and is not a release candidate.

## Experiment boundary

V21 isolates one observation change from the rejected v20 combination:

- current sensor: `traversal-history-policy-v15`;
- directional target gains retain v13's immediate entry-direction semantics;
- only the final four action-history inputs hold the direction chosen when an
  actor leaves a cell centre until it reaches any cell centre;
- v14 remains read-only compatible with held traversal direction in both the
  gains and history inputs;
- v13 remains read-only compatible with immediate gains and latest executed
  action history;
- action selection, collision, NavigationGuard, rewards, speeds, opponents,
  maps, and route-target logic are unchanged.

Compatibility and suite identity:

- sensor input count: 15 for v13-v15, 11 for v4-v12, 7 for v1/v3;
- behavior config SHA-256:
  `7bb17f6e5df4e5fce9eeed80b4a788127e36683d1ec9e09fe9d205177509d567`;
- suite version: 19;
- development seed: `2026080116`;
- selection seed reserved and unseen: `2026080117`;
- final seed unchanged and unseen: `2026071903`.

## Isolated pre-training probe

One disposable worker evaluated the existing v16 generation 2 network under
forced v15 semantics on the already-viewed seed `2026080101`, 24 maps. It
exited normally with no modal dialog. Both required neural-runner wall-event
rates were zero, authorizing only a fresh three-generation smoke run:

| Metric | Forced v15 result |
|---|---:|
| self-play runner survival | 62.5% |
| self-play runner wall-event rate | 0.0% |
| self-play runner recovery dependency | 95.8% |
| route-greedy runner survival | 54.2% |
| route-greedy runner wall-event rate | 0.0% |
| route-greedy runner recovery dependency | 95.8% |
| chaser-vs-random capture | 45.8% |

This was an off-distribution mechanical safety probe, not a candidate-quality
result. Its high recovery dependency was explicitly retained as a warning.

## Fresh smoke and transaction audit

Command:

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080118 --fresh --run-id navigation-runner-traversal-history-smoke-20260801-v1 train-safe 3
```

Training completed in about 302 seconds:

| Generation | chaser fitness | runner fitness |
|---:|---:|---:|
| 0 | 158.8 | 550.6 |
| 1 | 634.0 | 472.0 |
| 2 | 352.8 | 591.5 |

Read-only audit results:

- root manifest: `generation=2`, `next_generation=3`, seed `2026080118`;
- exactly three committed generation directories, generations 0-2;
- all three generations passed manifest checksum verification and pickle load;
- root state also reports `next_generation=3`;
- each role's `*_final.pkl` hash equals its same-generation evaluated champion;
- chaser champions are distinct across all three generations; runner champions
  are also distinct across all three generations;
- no temporary or partial file remains;
- no `metadata/selection.json` and no `evaluations/final.json` exists.

Seedless no-op command:

```powershell
.\venv\Scripts\python.exe .\main.py --run-id navigation-runner-traversal-history-smoke-20260801-v1 train-safe 3
```

It reported `already complete: 3/3; no files changed`. Before and after the
command, the run contained 27 files and had the same aggregate content digest:
`9745f52327aab68f6f4a90cbcd687b4d17059c4ede36c4d25ee462deb0e2409b`.

## Suite-19 development results

Every row below used one disposable worker, 24 maps, and seed `2026080116`.
There was no automatic evaluation retry and all four workers exited normally.
The formal-v3 comparison was recomputed on exactly the same maps.

| Model | self survive | route survive | self R wall | route R wall | self R ABAB | route R ABAB | self R recovery | route R recovery | random capture |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| formal v3 gen31 | 12.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 58.3% | 25.0% | 45.8% |
| v21 gen0 | 95.8% | 45.8% | 0.0% | 0.0% | 95.8% | 91.7% | 100.0% | 100.0% | 0.0% |
| v21 gen1 | 95.8% | 12.5% | 4.2% | 4.2% | 50.0% | 50.0% | 100.0% | 100.0% | 0.0% |
| v21 gen2 | 58.3% | 0.0% | 4.2% | 0.0% | 8.3% | 12.5% | 100.0% | 100.0% | 29.2% |

All generations had zero chaser and runner `blocked30` rates, and all observed
maximum recovery episodes were at most five frames. Those successes were not
enough to compensate for the survival, ABAB, recovery-dependency, and random
regression failures.

The continuation gate required, in the same generation:

- self-play runner survival 45%-65%;
- route-greedy runner survival 25%-50%;
- both roles' `blocked30` rates zero;
- runner wall-event and ABAB rates at most 5% in self-play and route-greedy;
- runner recovery dependency at most 25% in both matchups;
- maximum recovery duration at most 20 frames;
- chaser-vs-random capture no more than two percentage points below the
  same-suite formal baseline (45.8%, so at least 11/24 captures).

Gen0 failed self survival, ABAB, recovery, and random capture. Gen1 failed both
survival bands, ABAB, recovery, and random capture. Gen2 passed self survival,
blocked30, wall-event, and recovery-duration checks, but failed route survival,
ABAB, recovery dependency, and random capture. No generation qualified.

## Implementation and verification

The repository now evaluates development generations through a one-attempt
disposable worker. It accepts only a complete, request-matching atomic result,
does not write inside the evaluated run, suppresses Windows crash dialogs, and
turns native exit, timeout, malformed JSON, or partial metrics into a normal
supervisor error. The `evaluate-run` CLI now also prints the ABAB, blocked30,
and maximum-recovery fields required to make a one-shot result auditable.

TDD for the CLI metric output first failed because all six new labels were
absent, then passed after the output-only implementation. Relevant result:
`6 passed` in `tests/test_disposable_evaluation.py`.

Final repository gates after the CLI-only change:

- full pytest: `143 passed in 17.79s`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with LF-to-CRLF warnings only;
- final Python process count: zero.

No selection or final command was run. `AGENTS.md` is intentionally not
finalized because the overall navigation/runner objective remains incomplete.

## Pause and remaining risk

- preserved run:
  `runs/navigation-runner-traversal-history-smoke-20260801-v1/`;
- stopped at three generations; extending it to 10 would violate the declared
  development gate;
- selection seed `2026080117` was not evaluated;
- final seed `2026071903` was not evaluated;
- the old formal final remains unchanged at SHA-256
  `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`;
- no commit or push was performed;
- the underlying Windows/Python access violation remains isolated, not fixed;
  this run and all four suite-19 evaluation workers exited normally.

The next continuation should diagnose why learned v15 runners depend on guard
recovery in every game and why the chaser collapses against random movement,
using a newly versioned development experiment rather than extending this
failed run.
