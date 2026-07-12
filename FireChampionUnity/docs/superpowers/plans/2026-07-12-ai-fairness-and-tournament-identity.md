# AI Fairness And Tournament Identity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove false habit adaptation, make AI reaction outcomes independent of display frame rate, and give all three tournament opponents their authored DASH/HEAVY/TRICK identities.

**Architecture:** Keep tuning in balance JSON, add opportunity-entry latches to `PlayerActor`, and let `FireChampionAiController` roll jump/swing once per physical opportunity instead of once per frame. Extend tournament opponent data with character code and resolve it when constructing the right-side actor. Exclude tutorial-prescribed shots from persistent competitive habit memory.

**Tech Stack:** Unity 6000.4, C#, existing data-driven balance config, AI simulation and project validator.

---

### Task 1: Require reliable habit evidence

**Files:**
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Scripts/FireChampionAiController.cs`

- [ ] Add `habitMinimumSamples: 9` and raise `habitThreshold` to `0.45` in defaults and JSON.
- [ ] Gate generic offset, smash counter, and flat counter behind `TotalAiSamples() >= habitMinimumSamples`.
- [ ] Add validator scenarios proving empty, one-sample, and balanced 3/3/3 profiles do not trigger adaptation while a clear 7/1/1 profile does.

### Task 2: Make reaction rolls opportunity-based

**Files:**
- Modify: `Assets/Scripts/FireChampionRuntimeTypes.cs`
- Modify: `Assets/Scripts/FireChampionAiController.cs`

- [ ] Add `aiJumpOpportunityActive` and `aiSwingOpportunityActive` to `PlayerActor`, reset on every point.
- [ ] Roll jump/smash preparation only on entry into a grounded high-ball opportunity; keep the latch active until the shuttle leaves that window.
- [ ] Roll swing/shot choice only on entry into racket reach; keep the latch active until the shuttle leaves reach.
- [ ] Validate with identical random seeds at 30/60/144 FPS that the same opportunity yields the same jump/swing outcome.

### Task 3: Bind tournament roles

**Files:**
- Modify: `Assets/Scripts/TournamentProgression.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`

- [ ] Add `characterCode` to `TournamentOpponent`; bind rounds to `DASH`, `HEAVY`, and `TRICK`.
- [ ] Add `CharacterIndexForRound(CharacterConfig[] roster, int round, int fallback)` with case-insensitive lookup and clamped fallback.
- [ ] Construct the tournament right-side actor using the resolved opponent role without overwriting the player's menu selection.
- [ ] Validate the three round mappings against the loaded roster.

### Task 4: Protect competitive habit data

**Files:**
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [ ] Skip `RecordHumanShot` while mode is Tutorial so prescribed training actions do not bias later AI adaptation.
- [ ] Run full AI simulation and project validator, then ensure the auto-match stability Player QA still progresses and reaches Summary.
