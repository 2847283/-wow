# Navigation / Runner v20 probe abort (2026-08-01)

## Conclusion

The v20 cell-traversal implementation and automated gates passed. The initial
in-process causal evaluation terminated with a Windows fatal access violation,
so development evaluation was moved behind a one-attempt disposable worker.
That isolated probe then completed normally, but forced v14 introduced a
self-play runner wall-event game and collapsed route-greedy survival from
33.3% to 0.0%. It failed the predeclared mechanical safety probe and therefore
stopped before fresh training. There is no v20 run, selection, or final report,
and v20 is rejected as a behavior candidate.

The usable frozen model remains `formal-20260716-v3` generation 31.

## Evidence and implementation boundary

Existing v16 diagnostics localized the behavior loop more precisely:

- v16 generation 2 had runner ABAB in 14/24 self-play and 15/24 route-greedy
  games;
- 24 of those recorded ABAB events coincided with a tactical-goal change;
- none coincided with a guard action transition;
- the trace showed entry gains and the previous-action one-hot both invert when
  the runner crosses a boundary and immediately crosses back before reaching a
  cell centre.

V20 therefore changes only the current observation contract:

- current sensor: `cell-traversal-policy-v14`;
- old sensor v13 remains `action-history-policy-v13` and read-only compatible;
- `GameEnv` records the executed direction when an actor first leaves a cell
  centre and holds it until the actor reaches any cell centre;
- v14 uses that stable direction for both directional gains and its final
  four-value one-hot state;
- v13 still uses immediate entry direction and the latest executed action;
- v14 and v13 remain 15 inputs, v4-v12 remain 11, and v1/v3 remain 7;
- no action is overridden and legality, collision, physics, NavigationGuard,
  rewards, speeds, training opponents, route horizon, and map rules are
  unchanged.

Suite 18 isolates development seed `2026080112` and selection seed
`2026080113`. Final seed `2026071903` remains unchanged and unseen.

New untrained behavior config SHA-256:
`0847b3f4e966546d0a6ee91fbf74a77855bce3e4e4569e66c29dd3642bca283c`.

## TDD and gates

The public traversal test first failed with the exact boundary inversion:

```text
after_bounce gains [0.0, 0.0, -1.0, 1.0]
expected           [0.0, 0.0,  1.0,-1.0]
```

After the version-local implementation it passed and also proved that v13
still exposes the opposite/latest action state, while v14 releases its held
state at a cell centre.

Verification for the v20 behavior slice before evaluation isolation:

- sensor/game environment slice: `34 passed`;
- sensor/game/controller/checkpoint slice: `52 passed`;
- directly related tests: `107 passed`;
- full pytest: `136 passed`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with existing LF-to-CRLF warnings only.

All listed Python test processes ran serially with faulthandler and Windows
modal crash dialogs suppressed. They exited normally.

## Disposable development-evaluation boundary

After the direct fatal exit, `evaluate-run` was moved behind
`src.disposable_evaluation`:

- the supervisor creates one temporary result path outside the evaluated run;
- one child process performs one development-generation evaluation;
- only an atomically written, request-matching payload with all five complete
  `MatchSummary` records is accepted;
- native exit, timeout, stale identity, malformed JSON, or a missing metric
  field produces a normal `EvaluationWorkerError` in the supervisor;
- the development path never retries automatically and never writes into the
  run, manifest, selection, or final directories;
- `--force-current-sensor` is accepted only by `evaluate-run`.

Isolation TDD and gates:

- disposable/performance tests: `14 passed`;
- directly related isolation tests: `38 passed`;
- full pytest after isolation: `143 passed`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with existing LF-to-CRLF warnings only.

## Native failure evidence

Before the Python probe, one read-only PowerShell command that attempted to
parse two large existing diagnostic JSON files exited abnormally with code
`-532462766`. PowerShell reported an unhandled
`System.UnauthorizedAccessException (E_ACCESSDENIED)` while its Windows Error
Reporting path attempted to submit the exception. The command was not retried.

The later compact Python probe attempted to load v16 generation 2 and evaluate
it under forced v14 semantics on the already-viewed suite-14 development seed
`2026080101`. It exited with code 1 and faulthandler reported:

```text
Windows fatal exception: access violation
src/square.py:17 in _collides
src/square.py:36 in can_move
src/game_env.py:467 in legal_actions
src/game_env.py:186 in sense
src/navigation_guard.py:103 in resolve
src/game_env.py:548 in step
src/performance_eval.py:186 in run_match
```

There was no normal Python traceback and no result was produced. The final
Python process count was zero. Because equivalent corruption has previously
appeared at unrelated pure-Python lines and across multiple Python versions,
these last frames do not identify `square.py` or v20 as the root cause. The
underlying system/runtime instability remains isolated but unfixed.

## One isolated v14 safety probe

The new CLI executed exactly one disposable worker against the already-viewed
suite-14 development seed `2026080101`. The worker returned normally, the
supervisor exited with code 0, no modal appeared, and no persistent result was
written.

| Matchup / metric | Native v13 gen2 | Forced v14 gen2 |
|---|---:|---:|
| self-play runner survival | 58.3% | 62.5% |
| self-play runner wall-event rate | 0.0% | 4.2% |
| self-play runner recovery dependency | 95.8% | 100.0% |
| route-greedy runner survival | 33.3% | 0.0% |
| route-greedy runner wall-event rate | 0.0% | 0.0% |
| route-greedy runner recovery dependency | 95.8% | 91.7% |
| chaser-vs-random capture | 45.8% | 37.5% |

The old network is off-distribution under v14, so this is not a statement
about what a newly trained v14 policy could eventually learn. It is sufficient
to fail the frozen pre-training safety rule: both neural-runner wall-event
rates had to remain zero. Route survival and random regression also moved in
the wrong direction. The v20 smoke was therefore not authorized.

## Preserved state and pause boundary

- planned run id `navigation-runner-cell-traversal-smoke-20260801-v1` does not
  exist;
- no v20 generation was trained or committed;
- selection seed `2026080113` was not evaluated;
- final seed `2026071903` was not evaluated;
- the existing formal v3 final remains unchanged at SHA-256
  `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`;
- no commit or push was performed;
- `AGENTS.md` was not finalized because the original objective remains
  incomplete.

The next behavior experiment should split v20's two observation effects rather
than train the rejected combination: preserve v13's immediate directional
gains while changing only its final four history inputs to a held traversal
direction, or probe the inverse in a separately versioned diagnostic. It needs
a new plan and new development/selection seeds before any training.

The repository-side worker contains future development faults but does not fix
the underlying corruption. The documented system-stability branch still
requires explicit authorization before collecting crash dumps, changing BIOS
or voltage state, running repeated memory diagnostics, or performing clean-boot
stress tests.
