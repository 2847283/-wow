# Waypoint-prior initialization V24 plan

## Goal

Start a minority of each fresh NEAT population from clean, neural
waypoint-following behavior so evolution can spend its search budget learning
chase and escape tactics instead of first converging on wall requests and
Guard-dependent ABAB. Runtime observation, controller, physics, maps,
NavigationGuard, rewards, speeds, and opponents remain unchanged.

## Evidence and tradeoff

V23 generations 0-9 retained runner ABAB in 79.2%-100% of games and recovery
in 95.8%-100%, despite correct four-frame oscillation accounting. A fully
neural in-memory waypoint genome produced zero self/route wall, ABAB, and
recovery events and captured random runners 24/24, but runner survival was only
1/24. It is therefore a useful navigation prior, not a final policy.

Seeding all genomes would destroy exploration and overfit the route-greedy
behavior. V24 seeds exactly 10 of 50 genomes (20%) with ten deterministic
gain/stop-bias profiles and keeps 40 genomes normally random. Both roles use
the same role-aware waypoint inputs; NEAT fitness and mutation remain
unchanged.

## TDD slices

1. Add one public controller behavior test: every seeded profile chooses the
   waypoint direction in an open maze and stops at an exact zero waypoint.
   Verify RED before the initializer exists, then implement only the genome
   weight/bias profiles and re-speciate the population.
2. Add deterministic/count validation: reject invalid counts, seed the first
   sorted genome ids, preserve total population membership, and produce the
   same seeded policies for the same fresh population seed.
3. Wire seeding only into fresh `_initialize_state` for both populations.
   Persist initializer version/count in state and include them in
   `behavior_config_sha256`; resume never re-seeds.
4. Isolate suite22 with development seed `2026080126`, selection seed
   `2026080127`, unchanged final seed `2026071903`. Update final-selection
   fixtures and prove suite fingerprints remain disjoint.
5. Run direct tests, full pytest, pip check, compileall, and diff check. Create
   only `navigation-runner-waypoint-seeded-smoke-20260801-v1` with fresh seed
   `2026080128`, audit the transaction/no-op, and evaluate formal v3 plus every
   candidate generation only on suite22 development maps.

## Promotion rule

Do not run selection or final. Extend smoke from 3 to 10 only to observe the
seeded lineages if the three-generation transaction is sound. A separate
fresh 40-generation run is allowed only if a development generation shows a
credible joint path toward all unchanged gates: balanced self/route survival,
zero blocked30, wall and ABAB at most 5%, recovery dependency trending toward
10%, recovery duration at most 20 frames, and no more than a two-point
same-suite random-capture regression.
