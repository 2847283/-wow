# Network Match State Sync Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make direct-IP match completion, local win/loss presentation, statistics, profile recording, and host-initiated rematches consistent for both host and client.

**Architecture:** Extend the backward-compatible snapshot tail with explicit winner and match statistics. Add a small client-side transition tracker that converts host snapshots into local-player outcomes exactly once per match. Keep receiving snapshots while a client is on Summary so an active snapshot from a host rematch returns it to Playing. Extract net-crossing geometry into a pure helper with validator coverage.

**Tech Stack:** Unity 6000.4, C#, existing TCP line snapshot protocol, project validator and loopback QA.

---

### Task 1: Extend match snapshots

**Files:**
- Modify: `Assets/Scripts/FireChampionRuntimeTypes.cs`
- Modify: `Assets/Scripts/FireChampionNetworkLoopbackQa.cs`

- [ ] Append `matchWinner`, seven `MatchStats` integers, and `hasMatchState` after the existing 34 fields. Keep decoding packets with 16, 21, or 34 fields valid.
- [ ] Add `WinnerSide()` and `CreateMatchStats()` helpers. When the new tail is absent, infer the winner from games and then score.
- [ ] Extend loopback expected-snapshot equality so the real socket test proves the new tail survives encoding and decoding.

### Task 2: Add client transition tracking

**Files:**
- Create: `Assets/Scripts/FireChampionNetworkMatchSync.cs`
- Create: `Assets/Scripts/FireChampionNetworkMatchSync.cs.meta`
- Modify: `Assets/Scripts/FireChampionMatchFlow.cs`

- [ ] Implement `FireChampionNetworkMatchSync.Observe(GameSnapshot)` returning active/terminal transition, right-side local win/loss, winner, and whether profile completion should be recorded. Record completion once only after at least one active snapshot; a new active snapshot resets the per-match terminal latch.
- [ ] Generalize `FireChampionMatchFlow.ApplyCompletedMatch` with optional `Side playerSide = Side.Left`, so the network client can reuse progression logic from the right-side perspective without changing existing callers.

### Task 3: Integrate client summary and rematch

**Files:**
- Modify: `Assets/Scripts/FireChampionGame.cs`

- [ ] Add one `FireChampionNetworkMatchSync` field and reset it when explicitly starting a network-client match.
- [ ] While `screen == Summary` and mode is `NetworkClient`, continue network tick plus snapshot receive without sending gameplay input.
- [ ] On an active snapshot after Summary, clear summary state and return to Playing. On a terminal snapshot, copy synced stats, compute right-side title/tint, record the client profile exactly once, and save it.
- [ ] Capture winner/stats in every host snapshot. Preserve existing host completion behavior.

### Task 4: Fix net-crossing geometry

**Files:**
- Create: `Assets/Scripts/FireChampionCourtCollision.cs`
- Create: `Assets/Scripts/FireChampionCourtCollision.cs.meta`
- Modify: `Assets/Scripts/FireChampionGame.cs`

- [ ] Implement pure `CrossedNetTooLow(oldPosition, newPosition, netHeight)` using segment crossing at `x=0`, including a segment whose old point already lies inside the visual net width.
- [ ] Replace the private inline condition in `FireChampionGame` with the helper.

### Task 5: Validate state transitions and collision

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [ ] Validate active -> terminal -> duplicate terminal -> active transitions, right-side win/loss titles, and exactly-once completion recording.
- [ ] Validate snapshot round trip preserves winner and every stat field while legacy 34-field packets still decode.
- [ ] Validate `(-0.05, 1.30) -> (0.05, 1.00)` against a 1.25-high net returns true, a high crossing returns false, and same-side motion returns false.
- [ ] Run full Unity validation, Windows build, Player screenshot/stability QA, then update gap documentation and packages. A two-machine test remains a separate environment acceptance gate.
