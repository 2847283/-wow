# Drop Habit Adaptation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend the existing recent-shot habit system to learn player drop-shot usage and let AI counter a reliable dominant drop habit with a readable, fair front-court positioning response.

**Architecture:** Persist drop lifetime/recent data alongside high, flat, and smash data. Put habit classification, directional target adjustment, and player-facing explanation in a new pure `FireChampionAiHabitCounter` module so the controller remains an orchestrator and all counter logic is independently verifiable. Existing profiles migrate through zero-valued JSON fields and the current proportional recent-window seeding path.

**Tech Stack:** Unity 6000.4, C#, Unity `JsonUtility`, Resources JSON tuning, batchmode `FireChampionProjectValidator`, Windows Player QA.

---

### Task 1: Specify Four-Shot Persistence and Migration

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`
- Modify: `Assets/Scripts/FireChampionSettingsSaveReloadQa.cs`

- [x] **Step 1: Change the validator contract before implementation**

Add fixtures that record `High`, `Flat`, `Smash`, and `Drop`; require `D` in the recent window, a non-zero `aiDropRatio`, correct 36-shot trimming, and a lifetime-only legacy profile whose drop count remains zero after normalization.

```csharp
ProfileData legacy = new ProfileData
{
    aiHighSamples = 4,
    aiFlatSamples = 3,
    aiSmashSamples = 2,
    aiRecentShotHistory = ""
};
legacy.NormalizeAiMemory(tuning.habitRecentWindowSamples);
Require(errors, legacy.aiDropSamples == 0 && legacy.aiDropRatio == 0.0f,
    "AI legacy-memory check failed: migration invented drop samples.");
```

- [x] **Step 2: Confirm the pre-change contract mismatch**

Run:

```powershell
F:\Unity\Editor\Unity.exe -batchmode -nographics -quit -projectPath F:\东西\智能体\项目\ai小玩意\FireChampionUnity -executeMethod FireChampionProjectValidator.ValidateOrThrow -logFile F:\东西\智能体\项目\ai小玩意\outputs\unity-drop-habit-red.log
```

The read-only audit confirmed the old implementation rejected Drop and lacked all new persistence/counter fields. A deliberate red Unity launch was skipped once implementation was already active; later Unity runs exercised the complete replacement contract.

- [x] **Step 3: Extend the Player save/reload fixture**

Use lifetime values `4/7/2/3`, normalize into a 16-shot recent window, and require exact round-trip values and four ratios.

```csharp
profile.aiDropSamples = 3;
profile.aiDropRatio = 3.0f / 16.0f;
```

### Task 2: Implement Backward-Compatible Drop Memory

**Files:**
- Modify: `Assets/Scripts/ProfileData.cs`
- Modify: `Assets/Scripts/FireChampionShotHabitMemory.cs`

- [x] **Step 1: Add drop fields to `ProfileData`**

Add `aiDropSamples` and `aiDropRatio`; include them in total samples, dominant bias, and reset behavior.

```csharp
public int aiDropSamples;
public float aiDropRatio;
```

- [x] **Step 2: Extend the recent history format to `H/F/S/D`**

Map `ShotType.Drop` to `D`, sanitize it, count it, and include it in ratio calculation. Preserve all existing `H/F/S` strings unchanged.

```csharp
if (shot == ShotType.Drop)
{
    code = 'D';
    return true;
}
```

- [x] **Step 3: Extend lifetime-only migration to four categories**

Use four-element source, allocation, remainder, code, remaining, and accumulator arrays. A legacy JSON profile has drop count zero, so proportional migration cannot invent a `D` entry.

- [x] **Step 4: Inspect the focused diff**

Run:

```powershell
git diff -- Assets/Scripts/ProfileData.cs Assets/Scripts/FireChampionShotHabitMemory.cs
```

Expected: only four-shot persistence, migration, and reset changes.

### Task 3: Add Explainable Directional AI Counterplay

**Files:**
- Create: `Assets/Scripts/FireChampionAiHabitCounter.cs`
- Create: `Assets/Scripts/FireChampionAiHabitCounter.cs.meta`
- Modify: `Assets/Scripts/FireChampionAiController.cs`
- Modify: `Assets/Scripts/FireChampionAiSimulation.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`

- [x] **Step 1: Implement a pure counter classifier**

Return `None` until the recent sample minimum is met. Give a uniquely dominant drop its directional front-court branch; otherwise preserve the established H/F/S generic shift and smash-before-flat stacking order for mixed habits.

```csharp
public enum FireChampionAiHabitCounterKind { None, High, Flat, Smash, Drop }

public static FireChampionAiHabitCounterKind Resolve(
    ProfileData profile, BalanceAi tuning, int recentSamples)
```

- [x] **Step 2: Implement directional target adjustment**

Keep the established high/smash/flat behavior. For a drop habit, move toward the net: subtract on the right half and add on the left half. Do not grant movement speed, swing range, or success-rate bonuses.

```csharp
case FireChampionAiHabitCounterKind.Drop:
    return targetX + (side == Side.Right ? -tuning.dropCounterOffset : tuning.dropCounterOffset);
```

- [x] **Step 3: Add data-driven drop tuning**

Add and normalize these fields in `BalanceAi`, then mirror them in the Resources JSON:

```csharp
public float dropRatioThreshold = 0.38f;
public float dropCounterOffset = 0.40f;
```

Clamp ratio thresholds to `[0, 1]`; restore non-positive offsets from defaults.

- [x] **Step 4: Integrate the module into `BuildInput`**

Resolve one counter kind per call, apply it only during the normal think update, retain random mistakes and final court clamping, and add `adaptationBannerText` to the decision.

```csharp
FireChampionAiHabitCounterKind counterKind =
    FireChampionAiHabitCounter.Resolve(profile, tuning, recentHabitSamples);
ai.aiTargetX = FireChampionAiHabitCounter.AdjustTargetX(counterKind, tuning, ai.side, ai.aiTargetX);
```

- [x] **Step 5: Make adaptation feedback truthful**

Only show the banner while a real counter is active. Use contextual text such as `AI 前压防备你的短吊`; preserve the generic constant only as a defensive fallback at the game call site.

- [x] **Step 6: Separate drop attack and drop-counter simulation evidence**

Keep `tacticalDropDecisions` for AI offensive shot choice and add `dropHabitCounterDecisions` for learned player-drop positioning. Require every character/court combination to move its target toward the net and emit the contextual banner in the deterministic scenario.

### Task 4: Verify Behavior, Persistence, and Regression Safety

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`
- Modify: `Assets/Resources/FireChampion/Data/README.md`
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `outputs/LATEST_BUILD.txt` outside the Unity project after packaging

- [x] **Step 1: Verify thresholds and direction in the pure module**

Require no response below nine samples, no response for four-way balanced history, backward response for dominant high/smash, and front response for dominant drop on both court sides. Require the drop banner text to identify the response.

- [x] **Step 2: Verify mode and frame-rate isolation**

Keep tutorial recording disabled and retain identical 30/60/144 Hz opportunity results.

- [x] **Step 3: Run the complete Unity validator**

Run:

```powershell
F:\Unity\Editor\Unity.exe -batchmode -nographics -quit -projectPath F:\东西\智能体\项目\ai小玩意\FireChampionUnity -executeMethod FireChampionProjectValidator.ValidateOrThrow -logFile F:\东西\智能体\项目\ai小玩意\outputs\unity-drop-habit-validator.log
```

Expected: exit code 0 and `Fire Champion project validation passed` in the log.

- [x] **Step 4: Build the Windows Player**

Run:

```powershell
F:\Unity\Editor\Unity.exe -batchmode -nographics -quit -projectPath F:\东西\智能体\项目\ai小玩意\FireChampionUnity -executeMethod BuildFireChampion.BuildWindowsExe -logFile F:\东西\智能体\项目\ai小玩意\outputs\unity-drop-habit-build.log
```

Expected: exit code 0 and a refreshed `Builds/Windows/FireChampion.exe`.

- [x] **Step 5: Run Player persistence and stability QA**

Launch the Windows Player with the existing settings save/reload QA and 60-second automated match QA. Require successful save/load, the four exact habit fields, no exception/crash, and a clean process exit.

- [x] **Step 6: Update documentation and package immutable deliverables**

Document four-shot recent adaptation and its tuning fields, update the gap audit evidence, create new timestamped Windows/source ZIP files under `F:\东西\智能体\项目\ai小玩意\outputs`, calculate SHA-256 hashes, and update `LATEST_BUILD.txt`.

- [x] **Step 7: Final self-review**

Run:

```powershell
git diff --check
```

Expected: no whitespace errors. Confirm no Unity or Player process remains running and report any manual two-human/two-machine/long-soak evidence still outstanding.
