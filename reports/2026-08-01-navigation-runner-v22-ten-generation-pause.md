# Navigation / Runner v22 ten-generation pause (2026-08-01)

## Pause conclusion

V22 (`dual-action-state-policy-v16`) completed and saved ten transactional
generations as explicitly requested. The run is intact and repeatable, but it
is not a selected or releasable model: generations 0-9 were each evaluated on
the isolated suite-20 development set and none passed the joint promotion
gate. Generation 6 was closest, but its runner ABAB and recovery dependency
remained far above the limits. No selection or final evaluation was run.

The usable frozen model remains `formal-20260716-v3` generation 31.

## Root-cause evidence before v22

A crash-contained 24-map suite-19 trace of v21 generation 2 separated the
navigation failures by reason:

| Matchup / role | Recovery triggers | no-route-progress | Recovery games | Same-cell oscillation games |
|---|---:|---:|---:|---:|
| self-play runner | 286 | 264 | 24/24 | 23/24 |
| route-greedy runner | 65 | 64 | 24/24 | 23/24 |
| chaser-vs-random chaser | 53 | 35 | 21/24 | 19/24 |

The bounded frame histories repeatedly showed that v21 held the original
between-centres traversal direction while the actually executed controller
action alternated. In some examples the raw neural action alternated; in
others it remained fixed toward a wall while the local legal mask selected an
opposite direction on every other frame. This cleared the consecutive illegal
streak and produced position P-Q-P-Q until `no-route-progress` recovery.

Two read-only causal probes were rejected:

- cell commitment reduced same-cell oscillation to zero but migrated the
  failure into cell-level ABAB; runner recovery remained 24/24 in self-play
  and route-greedy;
- mapping candidate illegal requests to stop increased illegal-request
  recovery and did not remove voluntary same-cell reversal.

Diagnostic artifacts:

```text
reports/diagnostics/2026-08-01-navigation-v21-gen2-seed2026080116.json
reports/diagnostics/2026-08-01-navigation-v21-gen2-cell-commitment-seed2026080116.json
reports/diagnostics/2026-08-01-navigation-v21-gen2-illegal-hold-seed2026080116.json
```

## V22 implementation boundary

V22 changes observation only:

- current sensor: `dual-action-state-policy-v16`, 19 inputs;
- inputs 0-14 are exactly read-only v15 semantics: waypoint/route distance,
  bipolar legality, immediate entry gains, and held traversal U/D/L/R;
- inputs 15-18 are U/D/L/R for the latest final action actually applied after
  masking and NavigationGuard;
- v15, v14, and v13 remain read-only 15-input versions;
- v4-v12 remain 11 inputs and v1/v3 remain 7 inputs;
- old observations are zero-padded for the current 19-input network interface;
- speeds, maps, tactical target, legality, controller selection, movement,
  collision, guard thresholds, rewards, opponent pressure, and route horizon
  are unchanged.

Versioned identity:

```text
STATE_VERSION=9
sensor_version=dual-action-state-policy-v16
maze_version=comfortable-routes-v2
suite_version=20
development_seed=2026080120
selection_seed=2026080121 (unused)
final_seed=2026071903 (unused)
behavior_config_sha256=e7462190308022d50d65f8d7939fb3ab28a31c0c65380b8de98c4d31300853c1
```

Implementation plan:
`docs/superpowers/plans/2026-08-01-dual-action-state-policy-v22.md`.

## TDD and code gates

Vertical TDD evidence:

1. The boundary test first failed because the preserved-v15 constant did not
   exist and current had only 15 inputs.
2. After the minimum observation implementation, it proved traversal state
   remains stable while latest final action reports a reversal, then proved
   traversal clears at a centre while latest action remains observable.
3. The NEAT configuration test then failed exactly at `15 == 19`; both formal
   and small configs were changed only to 19 inputs and the test passed.
4. Suite tests failed on suite 19 / old seeds and passed after suite20
   isolation.
5. A guarded-sequence test proves current inputs 0-14 always equal v15 during
   normal movement, voluntary reversal, masked illegal requests, and recovery,
   while inputs 15-18 always equal the public final action.

Verification before training:

- sensor/environment/controller tests: `44 passed`;
- directly related tests: `90 passed`;
- full pytest: `144 passed in 19.60s`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with LF-to-CRLF warnings only.

All listed gate processes exited normally.

## Fresh ten-generation run and audit

Run identity:

```text
runs/navigation-runner-dual-action-state-smoke-20260801-v1/
seed=2026080122
generation=9
next_generation=10
```

Commands:

```powershell
.\venv\Scripts\python.exe .\main.py --seed 2026080122 --fresh --run-id navigation-runner-dual-action-state-smoke-20260801-v1 train-safe 3
.\venv\Scripts\python.exe .\main.py --run-id navigation-runner-dual-action-state-smoke-20260801-v1 train-safe 10
```

Training fitness output, retained only as transaction evidence:

| Generation | chaser fitness | runner fitness |
|---:|---:|---:|
| 0 | 943.6 | 821.1 |
| 1 | 657.4 | 623.7 |
| 2 | 554.3 | 630.7 |
| 3 | 143.6 | 588.8 |
| 4 | 1208.2 | 654.1 |
| 5 | 823.9 | 718.8 |
| 6 | 1086.8 | 482.7 |
| 7 | 1181.5 | 521.0 |
| 8 | 1555.4 | 818.1 |
| 9 | 1617.4 | 743.5 |

Audit results:

- manifest and committed state both report `next_generation=10`;
- exactly generations 0-9 are committed;
- all ten generation manifests and every referenced pickle passed checksum
  verification and loading;
- every role's `*_final.pkl` hash equals its same-generation evaluated
  champion hash;
- chaser has ten distinct champion hashes and runner has ten distinct champion
  hashes;
- no temporary or partial file remains;
- no selection metadata, selection work, or final report exists;
- seedless `train-safe 10` reported `already complete: 10/10`;
- before and after that no-op the run contained 76 files with identical tree
  digest
  `dd1026eb236ac86f1747bea0567ec4e9330069cfc4751b740329602f613f12fb`.

## Native-fault containment evidence

Two native exits occurred in disposable processes:

1. The first suite-20 formal-baseline evaluation worker exited
   `3221225477` with a faulthandler stack ending in `GameEnv.legal_actions`.
   The supervisor rejected the missing result and wrote nothing into either
   run. Because the user explicitly authorized rerunning Python, one manual
   retry of the identical deterministic request was made and completed.
2. The first generation-3 training worker exited `3221225477`, with a
   faulthandler stack again passing through `GameEnv.legal_actions`. The
   transactional supervisor reported `retry 1/8`, retried only uncommitted
   generation 3, then committed generations 3-9 and exited normally.

These stacks do not establish `game_env.py` as the cause: the same corruption
has historically appeared on unrelated pure-Python lines and multiple Python
versions. Repository isolation prevented partial commits and modal dialogs,
but the underlying system/runtime fault remains unfixed.

## Suite-20 development evidence before pause

The successful formal-v3 retry established an exact same-map random capture
baseline of 8/24 (33.3%). The candidate therefore needs at least 8/24; 7/24
would exceed the allowed two-point regression.

| Model | self survive | route survive | self R wall | route R wall | self R ABAB | route R ABAB | self R recovery | route R recovery | random capture |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| formal v3 gen31 | 33.3% | 0.0% | 4.2% | 0.0% | 8.3% | 0.0% | 91.7% | 50.0% | 33.3% |
| v22 gen0 | 75.0% | 41.7% | 0.0% | 0.0% | 95.8% | 95.8% | 100.0% | 100.0% | 25.0% |
| v22 gen1 | 79.2% | 54.2% | 0.0% | 0.0% | 83.3% | 79.2% | 95.8% | 91.7% | 25.0% |
| v22 gen2 | 79.2% | 33.3% | 8.3% | 8.3% | 91.7% | 83.3% | 100.0% | 100.0% | 29.2% |
| v22 gen3 | 100.0% | 29.2% | 4.2% | 4.2% | 62.5% | 62.5% | 66.7% | 66.7% | 4.2% |
| v22 gen4 | 70.8% | 37.5% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% |
| v22 gen5 | 70.8% | 33.3% | 4.2% | 0.0% | 100.0% | 95.8% | 100.0% | 100.0% | 62.5% |
| v22 gen6 | 45.8% | 25.0% | 4.2% | 4.2% | 91.7% | 91.7% | 100.0% | 100.0% | 62.5% |
| v22 gen7 | 91.7% | 33.3% | 12.5% | 8.3% | 100.0% | 100.0% | 100.0% | 100.0% | 29.2% |
| v22 gen8 | 62.5% | 16.7% | 0.0% | 0.0% | 100.0% | 83.3% | 100.0% | 100.0% | 58.3% |
| v22 gen9 | 20.8% | 50.0% | 0.0% | 0.0% | 91.7% | 79.2% | 100.0% | 95.8% | 95.8% |

All listed candidate matchups had zero blocked30 games. Maximum recovery
duration was within 20 frames; generation 5 reached the 20-frame ceiling on
the chaser side, while generation 6's relevant runner episodes ended within
three frames. Nevertheless, none passed the joint gate: balance, wall, ABAB,
recovery dependency, and random regression each failed in at least one
required matchup.

Generation 6 alone simultaneously met the two runner survival bands, the
runner wall limits, blocked30, recovery duration, and random-capture
regression gate. It still failed decisively because runner ABAB occurred in
22/24 games and recovery in 24/24 games in both required matchups, versus the
5% and 10% limits.

## Generation-6 navigation diagnosis

A bounded suite-20 trace was saved at:

```text
reports/diagnostics/2026-08-01-navigation-v22-gen6-seed2026080120.json
```

The v22 observation removed most of v21's same-cell ambiguity: runner
same-cell oscillation fell from 23/24 games to 5/24 in both self-play and the
route-greedy matchup. The remaining failure migrated to cross-cell ABAB:

| Matchup / runner | ABAB games | ABAB events | Events with tactical-goal change | Guard-transition events | Recovery games |
|---|---:|---:|---:|---:|---:|
| self-play | 22/24 | 41 | 26 | 0 | 24/24 |
| route-greedy | 22/24 | 41 | 26 | 0 | 24/24 |

The identical 26/41 association in both matchups points to tactical target
switching as one contributor, while the other 15 events show it is not the
only cause. No guard transition was associated with these events. V22 should
therefore not be extended blindly: the next fresh experiment should first
test a single, versioned cell-level target-hysteresis or anti-backtracking
hypothesis against this diagnostic, without changing speed, physics, guard,
or reward semantics at the same time.

## Preserved pause boundary

- ten generations are fully saved and audited;
- all ten generations were evaluated only on development seed `2026080120`;
- no generation passed the unchanged joint development gate;
- no further Python command is scheduled after the pause audit;
- suite20 selection seed `2026080121` remains unused;
- final seed `2026071903` remains unused and unseen;
- old formal final remains unchanged at SHA-256
  `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`;
- no 40-generation v22 run, 4.25-speed branch, GUI/manual gate, commit, or push
  was performed;
- `AGENTS.md` is not finalized because the original objective remains
  incomplete.

When the goal is resumed, the first bounded action is to write a TDD plan for
one cell-level target-stability hypothesis and validate it with the existing
generation-6 diagnostic before starting any fresh training. Only a future
generation that passes every unchanged development gate may authorize a
separate fresh 40-generation run. Selection and final remain forbidden until
then.
