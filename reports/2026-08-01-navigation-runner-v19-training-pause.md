# Navigation / Runner v19 random-pressure pause (2026-08-01)

## Conclusion

The v19 hypothesis was rejected by the predeclared three-generation development
gate. Expanding the chaser's seeded-random training pressure from one rotating
maze to all three available training topologies did not restore the held-out
random capture rate. It also did not solve the runner's ABAB or
NavigationGuard-dependency failures. The run therefore stopped at three
generations and was not extended to ten generations, selected, or evaluated on
the final suite.

This is a controlled negative result, not a released model. The usable frozen
model remains `formal-20260716-v3` generation 31.

## Implementation boundary

- `CHASER_SEEDED_RANDOM_EVAL_MAZES` is now 3.
- Every chaser is evaluated against one deterministic seeded-random policy
  stream across the three rotating training topologies.
- Seeded-random episodes retain the normal 450-frame training horizon.
- v18's route-greedy-only 900-frame horizon remains unchanged.
- Rewards, speeds, sensors, physics, NavigationGuard, self-play, Hall of Fame,
  stationary pressure, and route pressure were not changed.
- The random-pressure map count is included in `behavior_config_sha256`.
- Suite 17 isolates development seed `2026080109` and selection seed
  `2026080110`; final seed `2026071903` remained unchanged and unseen.

New behavior config SHA-256:
`2537900d8a846a65c673c65929be3b3280e50a641c6d11fb6bc87752347e03ec`.

## TDD and gates

RED-to-GREEN evidence:

1. The seeded-random topology test first observed only one random episode per
   chaser; after the minimum evaluator change it observed one episode per
   chaser per available topology, all at 450 frames.
2. The behavior payload test first failed on the missing random-map count; it
   passed after the count became part of the canonical behavior hash.
3. Suite tests first failed against the old suite constants; they passed after
   development and selection were isolated as suite 17 without changing the
   final seed.

Verification:

- evaluator tests: `19 passed`;
- directly related tests: `38 passed`;
- full pytest: `135 passed`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with existing LF-to-CRLF warnings only.

All Python processes ran serially with faulthandler and Windows modal crash
dialogs suppressed. No native exit, worker retry, traceback, or modal popup
occurred during the v19 gates, training, audit, or development evaluation.

## Fresh smoke and transaction audit

- run id: `navigation-runner-random-pressure-smoke-20260801-v1`
- seed: `2026080111`
- committed generations: 0 through 2
- root manifest: `generation=2`, `next_generation=3`
- aggregate run-tree digest:
  `bb7dd99d46af56611552781f9fde503085e37d4df0f50f4ea1585bbe724d7bc8`

All committed generation files passed checksum loading. Both populations have
three distinct champion hashes; every final hash equals its evaluated champion
hash. Root and committed state generation counters agree. No temporary files,
selection metadata, or final report exist. Repeating seedless `train-safe 3`
was a no-op and left all 27 files and the aggregate digest unchanged.

## Suite 17 development results

Formal v3 generation 31 captured the seeded-random runner in 41.7% of games on
the same 24 development maps, setting a 39.7% regression floor.

| Generation | Self runner survival | Route runner survival | Chaser vs random | Self runner wall | Route runner wall | Self runner ABAB | Route runner ABAB | Self runner recovery | Route runner recovery |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 83.3% | 33.3% | 16.7% | 8.3% | 0.0% | 91.7% | 87.5% | 100.0% | 100.0% |
| 1 | 95.8% | 20.8% | 4.2% | 62.5% | 41.7% | 33.3% | 50.0% | 100.0% | 87.5% |
| 2 | 95.8% | 54.2% | 20.8% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Both roles had zero blocked-30 games in every listed self-play and route-greedy
evaluation, but no generation met the joint continuation rule. Generation 0
entered the route-survival band but failed the self-survival, random-regression,
wall, ABAB, and recovery gates. Generations 1 and 2 also failed the balance,
random-regression, ABAB, and recovery constraints. Generation 2 removed runner
wall events but migrated entirely into ABAB/recovery-dependent behavior.

## Pause boundary

The v19 run is intentionally preserved at three generations. It must not be
resumed to ten or forty generations under the current hypothesis because no
smoke generation passed the frozen continuation gate. Selection seed
`2026080110`, formal 40-generation training, final evaluation, GUI validation,
commit, push, and final `AGENTS.md` synchronization were not performed.

The next experiment should target the policy's oscillatory action/recovery
interaction directly rather than adding more opponent exposure. It requires a
new single-variable plan, new development/selection seeds, and a unique fresh
run id before any more training.

The existing formal v3 final remains unchanged at SHA-256
`F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`.
