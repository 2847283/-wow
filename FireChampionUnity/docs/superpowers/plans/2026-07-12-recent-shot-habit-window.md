# Recent Shot Habit Window Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let AI adaptation follow the player's recent shot choices without deleting lifetime profile statistics or breaking existing save files.

**Architecture:** Add a focused habit-memory module that stores a compact `H/F/S` recent-history string in `ProfileData`, preserves the existing lifetime counters, and derives adaptation ratios from a configurable bounded window. Runtime profile normalization migrates legacy count-only profiles once; the AI controller reads recent sample totals while persistence remains backward compatible.

**Tech Stack:** Unity 6000.4, C#, `JsonUtility`, existing balance Resources JSON, Unity batchmode validator/build, built Player QA.

---

### Task 1: Define recent-memory behavior and migration tests

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add old-profile migration acceptance cases**

Create a count-only profile with no recent history, normalize it into a 12-shot window, and require non-empty sanitized history, a 12-sample cap, and a dominant ratio that remains consistent with the legacy 12/3/3 distribution.

- [x] **Step 2: Add changing-playstyle acceptance cases**

Record one full window of high shots followed by one full window of smashes. Require lifetime total to retain both windows while recent total remains capped and smash ratio becomes 1.0.

- [x] **Step 3: Add sanitization and reset acceptance cases**

Feed invalid/lowercase history characters, normalize, require only `H/F/S`, then reset and require lifetime counts, recent history, and ratios to clear together.

### Task 2: Implement the focused habit-memory module

**Files:**
- Create: `Assets/Scripts/FireChampionShotHabitMemory.cs`
- Create: `Assets/Scripts/FireChampionShotHabitMemory.cs.meta`
- Modify: `Assets/Scripts/ProfileData.cs`

- [x] **Step 1: Add backward-compatible profile storage**

Add `aiRecentShotHistory` with an empty default. Keep `aiHighSamples`, `aiFlatSamples`, and `aiSmashSamples` as lifetime counters so old records and settings QA retain their meaning.

- [x] **Step 2: Implement bounded recording**

Map only High/Flat/Smash to `H/F/S`, append the latest code, trim from the oldest end to the configured window, and recompute `aiHighRatio`, `aiFlatRatio`, and `aiSmashRatio` from recent history.

- [x] **Step 3: Implement deterministic legacy migration**

Sanitize existing history. If it is empty but lifetime counts exist, generate a proportion-preserving interleaved sequence capped to the window; then recompute recent ratios. The migration must not change lifetime counters.

### Task 3: Make window size data-driven and integrate runtime

**Files:**
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`
- Modify: `Assets/Scripts/FireChampionProfileRuntime.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Scripts/FireChampionAiController.cs`

- [x] **Step 1: Add `habitRecentWindowSamples` to balance data**

Author a default/resource value of 36 and normalize it so it is never below `habitMinimumSamples` and never above 256.

- [x] **Step 2: Migrate once during profile normalization**

Extend `NormalizeProfile` with an optional window argument and call habit-memory normalization. Pass the loaded balance value from `FireChampionGame` while preserving existing callers through a fallback default.

- [x] **Step 3: Record with the configured window**

Pass `balance.ai.habitRecentWindowSamples` from real match shot recording. Keep tutorial exclusion and unsupported-drop behavior unchanged.

- [x] **Step 4: Adapt from recent samples**

Use `RecentAiSamples()` for reliable-sample gating and adaptation banner gating. Keep the three ratio fields as the recent distribution used by positional and anti-smash decisions.

### Task 4: Prove persistence and runtime behavior

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`
- Modify: `Assets/Scripts/FireChampionSettingsSaveReloadQa.cs`

- [x] **Step 1: Extend persistence fixtures**

Require recent history to round-trip through normal JSON save/load, atomic backup recovery, and repaired-primary loading while lifetime counts remain intact.

- [x] **Step 2: Run Unity validator and Windows build**

Expected log markers: profile runtime validation passed, atomic profile recovery passed, AI controller validation passed, AI simulation passed, full project validation passed, and Windows build succeeded.

- [x] **Step 3: Run built Player QA**

Run the isolated settings save/reload report and a 60-second auto-match stability report. Require `passed=true`, backup recovery and primary repair success, finite state, score/rally progress, no long stall, and automatic Player exit.

### Task 5: Documentation and packaging

**Files:**
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `../outputs/LATEST_BUILD.txt`

- [x] **Step 1: Document lifetime versus recent semantics**

Explain that lifetime counts remain in the profile while only the latest 36 supported shots drive adaptation. Record migration and QA evidence.

- [x] **Step 2: Regenerate verified packages**

Create new Windows/source zips under `outputs`, exclude `FireChampionRecords` and Unity `Library`, inspect contents, and record SHA-256 hashes.
