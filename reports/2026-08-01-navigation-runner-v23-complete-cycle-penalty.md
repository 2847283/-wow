# Navigation / Runner v23 complete-cycle penalty (2026-08-01)

## Conclusion

V23 corrected an undercount in the original reward contract: when four cell
transitions or four same-cell positions first form P-Q-P-Q, all four frames
now enter the existing 0.25-per-frame oscillation budget instead of only the
fourth frame. Penalty values and caps did not change. A fresh ten-generation
run completed safely, but no generation passed the suite-21 development gate.
The accounting fix is retained; it is insufficient by itself and does not
authorize a 40-generation run, selection, or final evaluation.

The usable frozen model remains `formal-20260716-v3` generation 31.

## Rejected causal hypotheses before training

V22 generation 6 had runner ABAB in 22/24 self-play games and 22/24
route-greedy games. Two read-only probes on the already-viewed suite-20 maps
were rejected:

- holding the tactical target between cell centres reduced runner goal changes
  from 839/171 to 4/4, but ABAB remained exactly 41 events in 22/24 games in
  both matchups and recovery remained 24/24;
- zero-padding v22's final-action four-vector reduced ABAB to 16/24 and 15/24,
  but recovery triggers rose from 53 to 234 in self-play, route survival fell
  to 5/24, and chaser-vs-random capture fell to 6/24.

These results show target switching and the newest four inputs were not the
remaining causal driver.

## TDD implementation and identity

The cross-cell test first failed at `oscillation_frames: 1 != 4`, then passed
after the minimum counter correction. The same-cell test independently failed
at `subcell_oscillation_frames: 1 != 4`, then passed after its matching
correction. NavigationGuard thresholds, triggers, recovery actions, cooldown,
physics, controller selection, sensors, speeds, reward coefficients, and caps
were unchanged.

Version identity:

```text
STATE_VERSION=9
sensor_version=dual-action-state-policy-v16
maze_version=comfortable-routes-v2
NavigationGuard=complete-cycle-telemetry-v9
suite_version=21
development_seed=2026080123
selection_seed=2026080124 (unused)
final_seed=2026071903 (unused)
behavior_config_sha256=04189f5637d3553569cbbb225c2ad61e0bd89b2dcda45ad4dd97a7678ed636bc
```

Verification before training:

- directly related tests: `53 passed`;
- full pytest: `144 passed in 18.11s`;
- `pip check`: no broken requirements;
- `compileall`: passed;
- `git diff --check`: passed with LF-to-CRLF warnings only.

## Fresh ten-generation run and audit

```text
runs/navigation-runner-complete-cycle-penalty-smoke-20260801-v1/
seed=2026080125
generation=9
next_generation=10
```

Training fitness is transaction evidence only:

| Gen | Chaser | Runner |
|---:|---:|---:|
| 0 | 121.2 | 774.6 |
| 1 | 489.3 | 545.5 |
| 2 | 4.5 | 571.7 |
| 3 | 532.8 | 734.2 |
| 4 | 220.3 | 600.0 |
| 5 | 302.7 | 603.7 |
| 6 | 171.4 | 609.0 |
| 7 | 320.8 | 630.4 |
| 8 | 1128.7 | 729.5 |
| 9 | 1240.6 | 747.6 |

All workers exited normally with no retry. Audit results:

- manifest and committed state both report `next_generation=10`;
- generations 0-9 all passed checksum verification and pickle loading;
- both roles have ten distinct champion hashes;
- every generation's final hash equals its same-generation champion hash;
- no temporary/partial file, selection, or final report exists;
- seedless `train-safe 10` was a no-op;
- before and after the no-op there were 76 files with tree SHA-256
  `6b4dfd30d771af64820a723b335ac70c1dcee5c4cc93adbba7761670cc63975a`.

## Suite-21 development results

All rows use 24 maps and seed `2026080123`. The formal-v3 random baseline is
10/24 captures (41.7%), so a candidate needs at least 10/24.

| Model | self survive | route survive | self R wall | route R wall | self R ABAB | route R ABAB | self R recovery | route R recovery | random capture |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| formal v3 gen31 | 25.0% | 0.0% | 4.2% | 0.0% | 0.0% | 0.0% | 50.0% | 37.5% | 41.7% |
| v23 gen0 | 95.8% | 45.8% | 25.0% | 20.8% | 95.8% | 83.3% | 100.0% | 100.0% | 16.7% |
| v23 gen1 | 91.7% | 50.0% | 4.2% | 4.2% | 100.0% | 100.0% | 100.0% | 100.0% | 16.7% |
| v23 gen2 | 100.0% | 58.3% | 8.3% | 8.3% | 91.7% | 87.5% | 100.0% | 100.0% | 0.0% |
| v23 gen3 | 70.8% | 58.3% | 8.3% | 8.3% | 91.7% | 87.5% | 100.0% | 100.0% | 37.5% |
| v23 gen4 | 100.0% | 45.8% | 0.0% | 0.0% | 83.3% | 79.2% | 100.0% | 100.0% | 0.0% |
| v23 gen5 | 95.8% | 25.0% | 12.5% | 8.3% | 95.8% | 79.2% | 100.0% | 95.8% | 8.3% |
| v23 gen6 | 100.0% | 50.0% | 4.2% | 8.3% | 95.8% | 95.8% | 100.0% | 100.0% | 0.0% |
| v23 gen7 | 95.8% | 41.7% | 8.3% | 8.3% | 95.8% | 95.8% | 100.0% | 100.0% | 20.8% |
| v23 gen8 | 75.0% | 50.0% | 0.0% | 4.2% | 83.3% | 79.2% | 100.0% | 100.0% | 54.2% |
| v23 gen9 | 16.7% | 54.2% | 0.0% | 0.0% | 100.0% | 95.8% | 100.0% | 100.0% | 91.7% |

Every row had zero blocked30 games and recovery episodes no longer than 20
frames. Generation 8 restored random capture and came closest on walls and
survival, but remained far outside the self-survival, ABAB, and recovery
dependency gates. No generation qualified.

## Rejected action-lock probe and next direction

Applying the existing development-only cell commitment to generation 8
reduced runner ABAB only to 16/24 in each matchup, left recovery at 22/24 and
24/24, and collapsed runner survival to 5/24 self-play and 0/24 route-greedy.
Runtime action locking and anti-backtracking are therefore rejected.

An in-memory, untrained waypoint-prior genome was then evaluated on the same
development maps. It had zero runner/chaser wall events, ABAB, and recovery in
self-play and route-greedy, and captured random runners 24/24, but runner
survival was only 1/24 in both matchups. This proves a clean-navigation neural
starting point exists without a runtime override. The next version should
test a minority of deterministic waypoint-prior genomes in an otherwise
random fresh population so evolution learns escape tactics from navigable
behavior instead of first converging on Guard-dependent oscillation.

Selection seed `2026080124` and final seed `2026071903` remain unused. The old
formal final is unchanged at SHA-256
`F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`.
The underlying access violation remains isolated, not fixed. No commit or push
was performed, and `AGENTS.md` is not finalized while the overall goal remains
incomplete.
