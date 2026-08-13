# Navigation / Runner v17 route-pressure pause (2026-08-01)

## Conclusion

The v17 single-variable hypothesis was rejected after the predeclared
three-generation smoke gate. Increasing runner route-greedy training coverage
from one rotating map to all three available training topologies did not produce
held-out route survival and caused a severe chaser-vs-random regression in the
first three generations. The run was not extended to ten generations.

## Code boundary

- Added `RUNNER_ROUTE_GREEDY_EVAL_MAZES = 3` while leaving speeds, rewards,
  sensors, physics, NavigationGuard, self-play, Hall of Fame, stationary, and
  seeded-random semantics unchanged.
- Exposed `route_greedy_chaser` as a separate evaluator count.
- Added the route coverage count to `behavior_config_sha256`.
- Isolated development and selection behind suite 15 seeds `2026080103` and
  `2026080104`; final seed `2026071903` remained unchanged and unseen.
- New behavior config SHA-256:
  `1150b116992eac0dbe568dbc552add36dd7da2ac7caa478db9555dacb6f06e8c`.

TDD evidence:

- route coverage test failed first with missing key `route_greedy_chaser`, then
  passed after the minimum evaluator change;
- behavior-config test failed first with missing
  `runner_route_greedy_eval_mazes`, then passed after canonicalization;
- suite tests failed first on the v14/v15 boundary, then passed after isolation.

Verification before training:

- focused tests: `35 passed`;
- full pytest: `132 passed`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with existing LF-to-CRLF warnings only.

## Fresh smoke and persistence audit

- run id: `navigation-runner-route-pressure-smoke-20260801-v1`
- seed: `2026080105`
- committed generations: 0 through 2
- root manifest: `generation=2`, `next_generation=3`
- sensor: `action-history-policy-v13`
- worker retries: none

All referenced generation files passed the checksum loader. Both populations
produced three distinct champion hashes; every final hash equals its evaluated
champion hash. No temporary files, selection, or final report exist. Repeating
`train-safe 3` was a no-op: the run remained 27 files with aggregate digest
`e3c95882e4be5a76613dfe3112d72f47ff72147d64873c6473c31e3371e0eec4`.

## Suite 15 development results

Formal v3 generation 31 on the same 24 development maps captured the random
runner in 37.5% of games. The development regression floor was therefore 35.5%.

| Generation | Self runner survival | Route runner survival | Chaser vs random | Self runner recovery | Route runner recovery |
|---:|---:|---:|---:|---:|---:|
| 0 | 12.5% | 0.0% | 20.8% | 100.0% | 95.8% |
| 1 | 62.5% | 0.0% | 20.8% | 91.7% | 79.2% |
| 2 | 83.3% | 0.0% | 4.2% | 95.8% | 66.7% |

No generation met the continuation gate. Generation 1 was the closest only
because self-play survival was inside 45%-65%; it still failed route survival,
navigation dependency, wall/ABAB, and random-regression requirements.

## Native crash evidence

At approximately `2026-08-01T15:28+08:00`, the read-only command below exited
natively without a Python traceback while attempting to create the generation-1
deep diagnostic:

```powershell
.\venv\Scripts\python.exe -m tools.diagnose_navigation --candidate-run .\runs\navigation-runner-route-pressure-smoke-20260801-v1 --generation 1 --baseline-run .\runs\formal-20260716-v3 --seed 2026080103 --maze-count 24 --output .\reports\diagnostics\2026-08-01-navigation-v17-closest-seed2026080103.json
```

Windows displayed `python.exe - 应用程序错误`: instruction address
`0x00007FFA62A5CBD3` referenced `0xFFFFFFFFFFFFFFFF`; the memory could not be
read. The diagnostic JSON does not exist. The training manifest remained at
generation 2 / next generation 3 with generation-manifest SHA-256
`45ca36f12a8aec11f7f6e2457021bdb71a8f2f55f8d42083a61d7a344eda4c55`.
No Python crash window or process remained when enumerated, and no matching
Application event was available in the recent Windows log query.

This is another occurrence of the existing machine-level native/object
corruption symptom. It remains isolated by transactional training but is not
root-caused or fixed. The failed diagnostic was not retried after the user
reported the popup.

The existing formal v3 final remains unchanged at SHA-256
`F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`.

## Next safe development question

The next experiment should address the semantic mismatch between the 450-frame
training cutoff and the 900-frame real runner win condition for route-greedy
episodes. Merely adding more route maps is disproven. No implementation or new
training for that follow-up was started after this crash.

Selection seed `2026080104`, final evaluation, formal 40-generation training,
GUI validation, commit, push, and `AGENTS.md` final synchronization were not
performed.
