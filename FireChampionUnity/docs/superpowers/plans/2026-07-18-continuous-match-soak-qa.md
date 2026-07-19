# Continuous Match Soak QA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a built-Player soak test that repeatedly completes real Quick AI matches, rotates all four roles and three courts, detects cross-match stalls/state leaks/memory growth, and proves the real F-drive profile file is unchanged.

**Architecture:** Keep the existing single-match `FireChampionAutoMatchStabilityQa` unchanged for compatibility. Add a separate, deterministic `FireChampionContinuousMatchSoakQa` state machine that owns command-line parsing, fixture rotation, result assessment, per-match records, memory/profile gates, and report serialization. `FireChampionGame` remains the production-flow adapter: it captures read-only runtime samples, starts the requested fixture through `StartMatch` plus `PrepareQaAutoMatch`, snapshots/restores the in-memory profile, and fingerprints the real profile file.

**Tech Stack:** Unity 6000.4, C#, IMGUI runtime, Unity Player command-line QA, editor batchmode validator, Windows x64 Player.

---

### Task 1: Continuous soak model, fixture rotation, and parser

**Files:**
- Create: `Assets/Scripts/FireChampionContinuousMatchSoakQa.cs`
- Create: `Assets/Scripts/FireChampionContinuousMatchSoakQa.cs.meta`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add validator assertions that describe the missing contract**

Add parser checks for:

```csharp
FireChampionContinuousMatchSoakQaConfig soak = FireChampionContinuousMatchSoakQa.Parse(new[]
{
    FireChampionContinuousMatchSoakQa.ReportArgumentName, "soak.txt",
    FireChampionContinuousMatchSoakQa.DurationArgumentName, "10800",
    FireChampionContinuousMatchSoakQa.MinimumMatchesArgumentName, "12",
    FireChampionContinuousMatchSoakQa.QuitAfterReportArgumentName
});
```

Require `durationSeconds == 10800`, `minimumMatches == 12`, and `quitAfterReport == true`. Add fixture checks proving indices stay in range and the first 12 fixtures cover every role on both sides plus every court.

- [x] **Step 2: Run validator to confirm the missing type fails compilation**

Run:

```powershell
& 'F:\Unity\Editor\Unity.exe' -batchmode -nographics -quit -projectPath 'F:\东西\智能体\项目\ai小玩意\FireChampionUnity' -executeMethod FireChampionProjectValidator.ValidateProject -logFile 'F:\东西\智能体\项目\ai小玩意\outputs\unity-continuous-soak-red-20260718.log'
```

Expected: compile failure naming `FireChampionContinuousMatchSoakQa`.

- [x] **Step 3: Implement the focused QA types**

Create:

```csharp
public sealed class FireChampionContinuousMatchSoakQaConfig
public struct FireChampionSoakFixture
public struct FireChampionContinuousMatchSoakSample
public sealed class FireChampionContinuousMatchSoakQaResult
public static class FireChampionContinuousMatchSoakQa
```

The parser supports:

```text
-firechampion-qa-soak-report <path>
-firechampion-qa-soak-duration <seconds>
-firechampion-qa-soak-min-matches <count>
-firechampion-qa-exit-after-soak
```

Clamp duration to `5..86400` seconds and minimum matches to `1..10000`. `Fixture(index, roleCount, courtCount)` uses:

```csharp
left = index % roleCount;
right = (index + 1 + index / roleCount) % roleCount;
court = index % courtCount;
```

- [x] **Step 4: Run Unity compilation/validator**

Expected: parser and fixture assertions pass while later lifecycle assertions may still be pending.

### Task 2: Cross-match state machine and failure gates

**Files:**
- Modify: `Assets/Scripts/FireChampionContinuousMatchSoakQa.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add synthetic healthy and unhealthy lifecycle samples**

Build samples that model three fixtures with `Playing -> Summary -> Playing` transitions. Add failure cases for non-finite physics, a Summary that is not restarted within two seconds, paused gameplay, a new fixture with dirty score/game/match-over state, active gameplay with no movement/activity for more than 12 seconds, insufficient role/court coverage, and allocated-memory growth above 64 MiB after warmup.

- [x] **Step 2: Implement observation and transition requests**

`Observe(sample, deltaSeconds)` returns a one-shot `FireChampionContinuousMatchSoakAction.StartNextMatch` when a new fixture first reaches `Summary`. `MarkRestartRequested()` prevents duplicate requests. The next fixture must report `Playing`, `qaAutoPlay`, zero score/games, `!matchOver`, and `!paused` within two seconds.

Track separately:

```text
completedMatches, restartRequests, confirmedRestarts, scoreEvents,
leftRoleMask, rightRoleMask, courtMask, maxActiveStallSeconds,
maxSummaryTransitionSeconds, baseline/final/peak allocated memory,
profileSaveSuppressed, profileFileUnchanged, inMemoryProfileRestored
```

The run is complete only when both target duration and minimum match count are reached. A terminal state failure writes a report immediately instead of hanging until the requested duration.

- [x] **Step 3: Finalize and serialize an auditable report**

Report every gate and append one line per completed match containing fixture, roles, court, score, games, rally, errors, skills, serve faults, and elapsed seconds. `Passed` requires duration, minimum matches, finite/reset/transition/stall/memory gates, full configured coverage, and all three profile-isolation flags.

- [x] **Step 4: Run validator and confirm all synthetic branches pass**

Expected log lines:

```text
Fire Champion continuous match soak QA validation passed.
Fire Champion project validation passed.
```

### Task 3: Production-flow adapter and profile isolation

**Files:**
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add the QA entry after existing runtime QA setup**

In `Awake`, call:

```csharp
ApplyQaContinuousMatchSoak(FireChampionContinuousMatchSoakQa.FromCommandLine());
```

The entry sets `qaSuppressProfileSave = true`, captures `JsonUtility.ToJson(profile)`, captures `FireChampionFileFingerprint`, starts fixture zero, and launches the soak coroutine.

- [x] **Step 2: Add thin runtime callbacks**

Add methods with no independent gameplay logic:

```csharp
private void StartQaSoakFixture(int fixtureIndex)
private FireChampionContinuousMatchSoakSample CaptureContinuousMatchSoakSample()
private void RestoreQaSoakProfile(string json)
```

`StartQaSoakFixture` applies fixture role/court indices, calls `StartMatch(GameMode.QuickAi)`, then `PrepareQaAutoMatch()`. The sample reads production score, actors, shuttle, stats, state, profile-save suppression, and `Profiler.GetTotalAllocatedMemoryLong()`.

- [x] **Step 3: Restore the in-memory profile and verify disk isolation before reporting**

The coroutine restores the JSON snapshot through `JsonUtility.FromJson<ProfileData>` plus `NormalizeProfile()`, compares its normalized JSON to the snapshot, and compares the real profile path fingerprint. It must never call `ProfileStore.Save` during this cleanup.

- [x] **Step 4: Compile and rerun the full validator**

Expected: no behavior changes outside the requested QA arguments; all pre-existing validators remain green.

### Task 4: Documentation and built-Player proof

**Files:**
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`

- [x] **Step 1: Document command and evidence boundary**

Document the four soak flags, the fact that the run uses real 7-point scoring and rotates roles/courts, the report gates, and the strict limitation that it does not replace two-human feel testing or two physical-machine network acceptance.

- [x] **Step 2: Run final Unity validator and Windows build**

Write logs under `F:\东西\智能体\项目\ai小玩意\outputs` and require full validation plus:

```text
Build Finished, Result: Success
Fire Champion Windows build result: Succeeded
```

- [x] **Step 3: Run a real continuous Windows Player soak**

Run the built Player with a 600-second target, minimum 12 real matches, and exit-after-soak. If twelve normal 7-point matches need longer than 600 seconds, the state machine continues until the minimum is reached. Require `passed=true`, all four roles on each side, all three courts, at least 12 completed matches, profile isolation, memory budget, finite physics, reset correctness, and no long stall.

- [x] **Step 4: Rescan Player/Unity logs and processes**

Require no compile errors, unhandled exceptions, crash signatures, resource-load errors, `Unity`, `FireChampion`, or `UnityCrashHandler` processes left running.

### Task 5: Delivery refresh

**Files:**
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `../outputs/LATEST_BUILD.txt`
- Create: timestamped Windows and Unity-project ZIP files under `../outputs`

- [x] **Step 1: Record exact final evidence**

Add validator, build, continuous soak, existing local-PVP, settings persistence, and visible foreground performance report paths. Keep multi-hour, two-person, two-machine, NAT/firewall/jitter, and subjective audio/VFX acceptance explicitly open unless actually performed.

- [x] **Step 2: Package without deleting prior checkpoints**

Create timestamped archives, verify entries are non-empty and required files are present, compute SHA256 hashes, and update `LATEST_BUILD.txt` to point only at the newest verified pair.

- [x] **Step 3: Final review**

Run `git diff --check`, inspect the scoped diff, confirm every checklist line above is complete, and leave the active project goal open only for the genuinely manual/environmental acceptance items.
