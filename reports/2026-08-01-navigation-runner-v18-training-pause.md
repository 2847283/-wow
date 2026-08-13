# Navigation / Runner v18 route-horizon pause (2026-08-01)

## Conclusion

The v18 hypothesis was partially confirmed but rejected by the predeclared
joint continuation gate. Giving only the route-greedy runner matchup the real
900-frame game horizon immediately produced a runner that survived that matchup,
proving that the former universal 450-frame truncation hid the true win signal.
The same candidate badly exceeded the balanced-survival bands, remained highly
dependent on NavigationGuard, and regressed chaser-vs-random. The run therefore
stopped at three generations and did not proceed to selection or formal training.

## Implementation boundary

- `SelfPlayEvaluator._run_actors` now accepts an episode-specific frame limit.
- The normal default remains `TRAINING_FRAME_LIMIT=450`.
- `RUNNER_ROUTE_GREEDY_FRAME_LIMIT` equals the real
  `MAX_FRAMES_PER_EPISODE=900`.
- Only the `route_greedy_chaser` bucket receives the 900-frame limit.
- `current`, Hall of Fame, stationary, and seeded-random episodes remain 450.
- A public diagnostic records the applied frame-limit set per evaluator source.
- Rewards, speeds, sensors, physics, NavigationGuard, and the real `GameEnv`
  winner rule were not changed.
- The route horizon is included in `behavior_config_sha256`.
- Suite 16 isolates development seed `2026080106` and selection seed
  `2026080107`; final seed `2026071903` remained unchanged and unseen.

New behavior config SHA-256:
`b271998c1377cccd63e36d69539a7f86c6a88a633b878a2fba7df9f898c26eba`.

## TDD and gates

RED-to-GREEN evidence:

1. The horizon outcome test first failed because `_run_actors` rejected
   `frame_limit`; after the minimum change it proved 450 returns `truncated` and
   900 returns a real runner win.
2. The route-only protocol test first failed because horizon diagnostics did
   not exist; after implementation it proved all non-route sources use 450 and
   only `route_greedy_chaser` uses 900.
3. The behavior payload test first failed on the missing route horizon and then
   passed after canonicalization.
4. Suite tests first failed on the v15/v16 mismatch and then passed after the
   isolated constants changed.

Verification:

- evaluator tests: `18 passed`;
- directly related tests: `37 passed`;
- full pytest: `134 passed`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with existing LF-to-CRLF warnings only.

All Python gate processes enabled faulthandler and set the Windows error mode to
suppress modal crash dialogs. They ran serially and did not terminate natively.

## Fresh smoke and transaction audit

- run id: `navigation-runner-route-horizon-smoke-20260801-v1`
- seed: `2026080108`
- committed generations: 0 through 2
- root manifest: `generation=2`, `next_generation=3`
- sensor: `action-history-policy-v13`
- aggregate run-tree digest:
  `d5b7e40a92469d2691d5d5526e2071cd333ce41a477e95e4c617d7e638c5f5e7`

All committed generation files passed checksum loading. Both populations have
three distinct champion hashes; every final hash equals its evaluated champion
hash. No temporary files, selection, or final report exist. Repeating seedless
`train-safe 3` was a no-op and left all 27 files and the aggregate digest
unchanged.

### Isolated worker corruption

The first attempt at generation 1 exited with code 1 after an impossible Python
type mutation in `AllocationLightFeedForwardNetwork.activate`: a value used in
`dict * float` should have been numeric. The traceback surfaced as
`stationary_runner pair evaluation failed`. The generation was not committed;
the supervisor retried only generation 1 and subsequently committed generations
1 and 2. The outer command returned 0 and no modal popup appeared.

This remains evidence of the existing machine-level native/object corruption.
Transaction isolation worked, but the underlying fault is not fixed.

## Suite 16 development results

Formal v3 generation 31 captured the seeded-random runner in 54.2% of games on
the same 24 development maps, setting a 52.2% regression floor.

| Generation | Self runner survival | Route runner survival | Chaser vs random | Self runner recovery | Route runner recovery |
|---:|---:|---:|---:|---:|---:|
| 0 | 100.0% | 8.3% | 16.7% | 100.0% | 100.0% |
| 1 | 91.7% | 58.3% | 16.7% | 100.0% | 100.0% |
| 2 | 58.3% | 0.0% | 16.7% | 66.7% | 41.7% |

Generation 1 confirms that a real route win signal changes the learned behavior,
but it fails every balancing/navigation constraint. Generation 2 reaches the
self-play survival band and removes route ABAB, yet loses route survival and
still fails recovery, wall, and random-regression gates. No generation meets the
continuation rule.

## Next controlled experiment

The next single-variable question is whether chaser seeded-random coverage must
match the three-topology runner route coverage. Current chaser fitness still sees
only one seeded-random map per generation, while runner route pressure covers
three maps. A future v19 should add a versioned chaser random map-count boundary,
keep the v18 route horizon unchanged, and use a fresh development/selection suite.
It must be planned and TDD-tested before another run.

No v19 code or training was started here. Selection seed `2026080107`, formal
40-generation training, final evaluation, GUI validation, commit, push, and
`AGENTS.md` final synchronization were not performed.

The existing formal v3 final remains unchanged at SHA-256
`F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`.
