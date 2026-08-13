# Balanced Bipolar Policy v15 Plan

**Goal:** Recover the autonomous navigation demonstrated by the old v8
observation contract while shifting runner selection pressure away from
route-greedy over-specialisation and toward current/Hall-of-Fame neural
chasers.

**Evidence:** On development seed `2026073005`, old v8 gen16 with the original
8/30/ABAB guard semantics survives route-greedy on 20/24 maps with runner
recovery in only 3/24 games, but survives its same-generation neural chaser on
only 7/24. The same runner requests the exact opposite of its tactical
waypoint on 8,620/18,477 route-greedy frames. A pure waypoint runner loses all
24 maps. Therefore raw waypoint reversal is tactical evidence, not a recovery
condition or a navigation penalty.

## Behavior changes

- Add current sensor version `balanced-bipolar-policy-v12`.
- Give it the already-versioned v8 behavior: 11 inputs, stable tactical runner
  target, bipolar legality, entry-direction gain alignment, immediate
  collision legality, and action 0 available to the neural policy.
- Keep v3-v11 observation and action contracts read-only and unchanged.
- Retain raw waypoint reversal telemetry in diagnostics, but remove it from
  recovery triggers, fitness penalties, and the clean-navigation predicate.
- Retain the same-cell oscillation detector in the existing bounded
  oscillation budget; it remains telemetry/fitness only and does not override
  actions.
- Remove the experimental all-clean bonus. The specified recovery penalty
  (`20`, capped at `100`) and oscillation penalty (`0.25/frame`, capped at
  `50`) remain unchanged.
- Keep self-play, Hall of Fame, stationary, route-greedy, and seeded-random
  opponents. Evaluate stationary and route-greedy runner episodes on one
  deterministic rotating training maze each instead of all three every
  generation. This keeps coverage over generations while increasing the
  relative weight of neural opponents.
- Use suite v13, development seed `2026073007`, selection seed `2026073008`;
  keep unseen final seed `2026071903`.

## TDD and verification

1. Add failing tests proving current observations/legal actions match v8,
   current networks may request action 0, and v11 networks still may not.
2. Replace waypoint-reversal trigger/penalty tests with telemetry-only tests.
3. Add evaluator-count tests for one rotating stationary and route-greedy maze
   per generation and for deterministic rotation.
4. Implement the minimum changes and update behavior hashing/versioned suite.
5. Run focused tests, full pytest, pip check, compileall, and diff check.
6. Force old v8 gen16 through the new current sensor on seed `2026073005`; the
   result must match its native v8 behavior before fresh training.
7. Run a unique fresh three-generation smoke at seed `20260730`, audit
   interruption-safe artifacts/no-op, and evaluate all three generations on
   development seed `2026073007`.
8. Extend only if navigation and self-play/route balance show a credible trend.
   Do not use selection seed `2026073008`, speed 4.25, or final until the
   existing gates authorize them.
