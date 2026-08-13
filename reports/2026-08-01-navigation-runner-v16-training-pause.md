# Navigation / Runner v16 training pause (2026-08-01)

## Pause boundary

The fresh action-history development run has been trained to the user-requested
pause boundary and is now stopped:

- run id: `navigation-runner-action-history-smoke-20260801-v1`
- seed: `20260801`
- sensor: `action-history-policy-v13`
- behavior config SHA-256: `80df0c77c513c50388f3e59411f19e18f7c5680587e6c92421e368801c781cfb`
- committed generations: `0` through `9`
- root manifest: `generation=9`, `next_generation=10`
- final committed pair: generation 9

The first three generations were created fresh. The run was then resumed without
supplying a seed and completed to a total target of ten generations:

```powershell
.\venv\Scripts\python.exe .\main.py --run-id navigation-runner-action-history-smoke-20260801-v1 train-safe 10
```

The supervisor inherited seed `20260801` and committed generations 3 through 9.
The command exited with code 0.

## Persistence audit

- All ten committed generation manifests and every referenced pickle passed the
  repository checksum loader.
- `training_state.pkl` and the root manifest both report
  `next_generation=10`.
- Chaser and runner final hashes equal their evaluated champion hashes in all
  ten generations.
- Chaser champions are unique across all ten generations; runner champions are
  also unique across all ten generations.
- No `.tmp` / `.tmp-*` files remain.
- The run has no `metadata/selection.json` and no `evaluations/final.json`.
- A second `train-safe 10` invocation returned the expected no-op. The run tree
  remained 76 files with aggregate digest
  `b24ce8280a32bedaf5a90cfd0b847dee317d482963f0f02ccd994bd0030bef63`.
- The existing formal v3 final remains unchanged at SHA-256
  `F45AC8BF722364213F5CC3469F5C876AC5CB6BCABD343EDE374580353D1976FD`.

## Known development evidence before the pause

Generation 2 was evaluated on suite 14 development seed `2026080101`. It was the
first three-generation candidate in this experiment to place both survival
metrics inside their target bands while reporting zero wall-event games:

- self-play runner survival: 58.3%
- runner versus route-greedy survival: 33.3%
- chaser versus seeded-random capture: 45.8%

It is not a selectable candidate yet. NavigationGuard dependency remained far
above the 10% gate, and cell-level ABAB oscillation increased even though the
same-cell reversal symptom decreased. No post-generation-2 behavior evaluation
was run before this pause.

## Resume point

The goal is intentionally paused, not complete. On the next explicit resume:

1. evaluate generations 3 through 9 only on suite 14 development seed
   `2026080101`;
2. deep-diagnose the best development candidate if one improves navigation
   recovery without losing the survival bands;
3. do not open selection seed `2026080102` until the development gate passes;
4. do not run the final suite unless a schema-v2 selection is frozen;
5. do not update `AGENTS.md` until the full goal is actually complete.

No selection, formal 40-generation run, final evaluation, GUI gate, commit, or
push was performed at this pause boundary.
