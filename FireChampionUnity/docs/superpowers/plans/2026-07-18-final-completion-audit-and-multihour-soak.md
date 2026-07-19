# Final Completion Audit And Multi-Hour Soak Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the remaining locally automatable completion gaps by isolating runtime QA adapters from the main game file, reconciling stale art documentation, and proving the rebuilt Windows Player across a three-hour real-match soak.

**Architecture:** First replace string-coupled rally endings with a typed outcome and route every profile write through one feedback policy so failures cannot masquerade as success. Then convert `FireChampionGame` to a partial class and mechanically move only its command-line QA adapter methods into `FireChampionGame.QaAdapter.cs`; production fields and methods remain owned by the main partial. After compilation and focused regressions, run the exact rebuilt Player for 10,800 seconds with full role/court rotation, profile isolation, memory gates, and per-match evidence.

**Tech Stack:** Unity 6000.4.10f1, C#, Unity batchmode validator/build, Windows x64 Player, existing continuous-match soak QA.

---

### Task 1: Freeze The Completion Audit

**Files:**
- Inspect: `README.md`
- Inspect: `docs/GapAnalysis-20260618.md`
- Inspect: `docs/CurrentGapAudit-20260619.md`
- Inspect: `docs/ArtDirectionAndAssetBriefs-20260619.md`
- Inspect: `Assets/Scripts/FireChampionGame.cs`

- [x] **Step 1: Classify every remaining gap**

Record which gaps are locally automatable and which require two humans, two physical machines, real firewall/NAT conditions, or subjective listening/feel review. Do not treat relay, room codes, unlock progression, replay analytics, or expanded art content as original-scope blockers unless the original target explicitly required them.

- [x] **Step 2: Confirm the refactor boundary**

Require that `ApplyQaRoleOverride` plus the contiguous block from `ApplyQaLaunch` through `FinalizeQaSoakIsolation` contain command-line QA setup/sampling only. Confirm `IsFinite` is used only by the local-PVP QA driver and `UnityEngine.Profiling.Profiler` only by soak sampling.

### Task 2: Close Save-Feedback And Rally-Outcome Bugs

**Files:**
- Create: `Assets/Scripts/FireChampionProfileSaveFeedback.cs`
- Create: `Assets/Scripts/FireChampionProfileSaveFeedback.cs.meta`
- Modify: `Assets/Scripts/FireChampionRuntimeTypes.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add failing validator contracts**

Require typed rally outcomes to map `Net`, `Out`, `Landing`, and `Qa` to stable display text; require only `Landing` to be practice-target eligible. Require save feedback to return the authored success message on success, the real `ProfileStore.LastStatus` on failure, and a non-empty fallback when the status is missing.

- [x] **Step 2: Implement typed rally outcomes**

Add a `FireChampionRallyEndReason` enum and a focused formatter/eligibility helper. Change `ScorePoint` and `TryEvaluatePracticeLanding` to consume the enum; keep the optional QA detail string only for synthetic summary setup. Remove every gameplay comparison against the localized string `"落地"`.

- [x] **Step 3: Centralize profile-save feedback**

Add a pure `FireChampionProfileSaveFeedback.Message` helper and a single `TrySaveProfile` adapter in `FireChampionGame`. Settings success banners must appear only after a successful write; failures must show and log the real store status. Tournament transitions that require persistence must stay on the current screen when saving fails. Match/network summaries must append the save failure instead of silently claiming completion persistence.

- [x] **Step 4: Run validator and source scans**

Require all new contracts and the full validator to pass. Require no direct `ProfileStore.Save(profile)` calls outside the centralized adapter/destruction path and no practice landing logic keyed by localized text.

### Task 3: Extract The Runtime QA Adapter

**Files:**
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Create: `Assets/Scripts/FireChampionGame.QaAdapter.cs`
- Create: `Assets/Scripts/FireChampionGame.QaAdapter.cs.meta`

- [x] **Step 1: Preserve a red structural assertion**

Before editing, record that `FireChampionGame.cs` is about 2,894 lines and directly contains `ApplyQaLaunch`, `RunQaLocalPvpFlow`, and `CaptureContinuousMatchSoakSample`.

- [x] **Step 2: Perform the mechanical partial-class split**

Change the declaration to:

```csharp
public sealed partial class FireChampionGame : MonoBehaviour
```

Move the QA-only methods without changing their bodies into a new partial file with:

```csharp
using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.Profiling;

public sealed partial class FireChampionGame : MonoBehaviour
{
    // Existing QA adapter methods, moved verbatim.
}
```

Remove now-unused `System.Collections`, `System.IO`, and `UnityEngine.Profiling` usings from the main file. Do not rename methods, change call order in `Awake`, change gameplay fields, or add a second implementation.

- [x] **Step 3: Verify structural ownership**

Require every moved method name to appear exactly once across the two partial files, the main file to be materially smaller, and the new adapter to contain no production `Update`, `OnGUI`, scoring, physics, AI, or renderer ownership.

- [x] **Step 4: Run the full Unity validator**

Run `FireChampionProjectValidator.ValidateOrThrow` in batchmode. Require the continuous soak, local-PVP flow, settings/recovery, AI, layout/resources, three-round TCP loopback, and complete project validation pass lines.

### Task 4: Reconcile Documentation

**Files:**
- Modify: `docs/ArtDirectionAndAssetBriefs-20260619.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `README.md` only if command or ownership text is stale

- [x] **Step 1: Remove obsolete animation-pending claims**

Update the art overview and history so they state that four approved role masters and four normalized 4x4 animation sheets are integrated. Keep higher-fidelity courts, expanded VFX frames, additional reaction/attack clips, and polish-grade audio as optional future polish.

- [x] **Step 2: Record the QA adapter ownership**

Document that `FireChampionGame.QaAdapter.cs` contains thin production-flow accessors while `FireChampionContinuousMatchSoakQa`, `FireChampionContinuousMatchSoakState`, and `FireChampionLocalPvpFlowQa` own parsing, state, assessment, and reports.

### Task 5: Harden Automated And Untrusted-Data Boundaries

**Files:**
- Create: `Assets/Scripts/FireChampionQaReportWriter.cs`
- Modify: `Assets/Scripts/FireChampionQaPerformance.cs`
- Modify: `Assets/Scripts/FireChampionSettingsSaveReloadQa.cs`
- Modify: `Assets/Scripts/FireChampionAutoMatchStabilityQa.cs`
- Modify: profile/network validation modules as justified by focused tests
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Contain every text-report write failure**

Route performance, settings/recovery, and single-match stability report writes through one exception-safe writer. A write failure must log a precise error and must never skip a requested `Application.Quit`.

- [x] **Step 2: Validate profile semantics after JSON parsing**

Treat structurally valid but nonsensical profile JSON as untrusted input. Normalize bounded indices, keys, counters, recent habit memory, tournament state, and text fields without losing backward compatibility; add pure validator contracts for malformed semantic fixtures.

- [x] **Step 3: Reject unreasonable network snapshot values**

Keep backward-compatible 34/42/50-field decoding, but reject non-finite and physically unreasonable scores, positions, velocities, timers, winner/side enums, and metadata before a snapshot reaches live game state. Extend protocol and real-loopback fixtures.

- [x] **Step 4: Re-audit gameplay tuning ownership**

Move remaining balance-sensitive production numbers into the existing `fire_champion_balance.json` schema where they are not structural geometry or protocol constants. Preserve defaults and validator coverage.

- [x] **Step 5: Run focused and full validation**

Require the new failure/range/normalization contracts plus all existing persistence, AI, gameplay, UI, local-PVP, soak, and three-round network loopback checks.

### Task 6: Expand Built-Player Acceptance Coverage

**Files:**
- Create: focused mode-flow QA state/report modules
- Create or modify: runtime performance-recorder QA module
- Modify: `Assets/Scripts/FireChampionGame.QaAdapter.cs`
- Modify: network QA launch/flow only as needed for two Player processes
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Prove tutorial, practice, and tournament production flows**

Drive the real private production paths from the thin QA adapter and write isolated built-Player reports. Require tutorial progression/completion, practice target/hit/history commit, and tournament round/resume/final completion without mutating the user's real profile.

Evidence: `outputs/fire_champion_mode_flow_player_20260719-r1.txt` passed all production-flow, finite-state, return-to-menu, profile-memory restore, and profile-file isolation gates in the Windows Player.

- [x] **Step 2: Add official runtime performance counters**

Use supported Unity runtime recorders for main-thread time, GC allocation, and total/allocated memory where available. Report recorder validity and samples separately from existing frame-time gates so Null-graphics runs cannot masquerade as visible-render evidence.

Evidence: `outputs/fire_champion_profiler_player_20260719-r1.txt` passed visible-render, frame-time, official main-thread recorder, and official memory-recorder gates in a non-development Windows Player. It also records `GC Allocated In Frame` as explicitly unavailable in that release configuration.

- [x] **Step 3: Prove a real two-Player direct-IP session**

Launch separate host and client Player processes on loopback, exchange production input/snapshot traffic, observe scoring/summary synchronization and disconnect cleanup, and write one aggregate report. Keep two physical machines, NAT, firewall, packet loss, and jitter as environmental acceptance gates.

Evidence: `outputs/fire_champion_two_player_aggregate_20260719-r5.txt` passed with two independent Windows Player processes, bidirectional production traffic, RTT samples, synchronized 7:0 / 1:0 terminal state, zero malformed packets, remote disconnect detection, clean process exits, and unchanged profile files.

- [x] **Step 4: Run focused built-Player regressions**

Require each new report to pass, all report/profile paths to stay on F drive, Player logs to contain no real error/crash marker, and every launched process to exit.

Evidence: final settings, local-PVP, all-mode, visible performance, 60-second auto-match, and two-Player direct-IP reports under `outputs` all passed against the same final Player; all launched processes exited and focused log scans found no fatal marker.

### Task 7: Rebuild And Focused Regression

**Files:**
- Create: final validator/build logs under `../outputs`
- Create: final settings and local-PVP reports under `../outputs`

- [x] **Step 1: Build Windows x64**

Run `BuildFireChampion.BuildWindowsExe`. Require complete validation plus `Build Finished, Result: Success` and `Fire Champion Windows build result: Succeeded`.

Evidence: `outputs/unity-final-audit-build-20260719-r1.log` contains complete validation, `Build Finished, Result: Success`, and the successful x64 output line.

- [x] **Step 2: Run final focused Player regressions**

Run settings save/recovery and local-PVP reports against the rebuilt Player. Require `passed=true`, F-drive storage, backup recovery/repair, both-human control paths, 7:0 Summary completion, profile isolation, and clean Player logs.

Evidence: `outputs/fire_champion_final_settings_20260719-r1.txt`, `outputs/fire_champion_final_local_pvp_20260719-r1.txt`, `outputs/fire_champion_final_mode_flow_20260719-r1.txt`, `outputs/fire_champion_final_profiler_20260719-r1.txt`, `outputs/fire_champion_final_stability_60s_20260719-r1.txt`, and `outputs/fire_champion_two_player_aggregate_final-20260719-r1.txt` all passed.

- [x] **Step 3: Capture the Player manifest hash**

Hash every relative file path plus SHA-256 in `outputs/FireChampionWindows`. Record the file count and aggregate manifest SHA-256 so the multi-hour evidence can be tied to the packaged binary.

Evidence: `outputs/FireChampionWindows-final-20260719-r1.sha256.txt` records 146 files. Its SHA-256 is `18AA17BF53DC41D3EEDF40AF8BC2FFAB948DF95AE607BAC395699862BC70C163`; `FireChampion.exe` is `FE5E81292DF0F6591DCEEC172141B6F0F22D7CBB853DE83786B725E1BC68BEEE`.

### Task 8: Three-Hour Real-Match Soak

**Files:**
- Create: `../outputs/FireChampion_continuous_soak_final_3h_20260718.txt`
- Create: `../outputs/FireChampion_continuous_soak_final_3h_player_20260718.log`

- [x] **Step 1: Run the final Player for 10,800 seconds**

Use:

```text
-batchmode -nographics
-firechampion-qa-soak-duration 10800
-firechampion-qa-soak-min-matches 300
-firechampion-qa-exit-after-soak
```

The state machine may continue beyond three hours if 300 matches or full coverage/memory warmup are not yet complete.

Evidence: `outputs/fire_champion_continuous_soak_final_3h_20260719-r1.txt` measured 10,802.79 seconds and completed 464 matches against the final manifested Player.

- [x] **Step 2: Validate the report and cleanup**

Require `passed=true`, measured duration at least 10,800 seconds, at least 300 completed matches, restart requests equal confirmed restarts, masks `15/15/7`, finite/bounded state, valid resets/transitions, no stall/timeout, memory growth within 64 MiB, all profile-isolation gates true, no error/crash log matches, and no Unity/Player process left.

Evidence: the report passed every gate with 463/463 restarts, role/court masks 15/15/7, 1,792 bytes peak allocation growth, profile file and memory restoration, and zero failure text. The Player log had zero broad error markers and no Player/Unity process remained.

### Task 9: Refresh Delivery

**Files:**
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `../outputs/LATEST_BUILD.txt`
- Create: timestamped Windows/source ZIP files under `../outputs`

- [x] **Step 1: Record exact three-hour evidence and remaining boundary**

Close the automated multi-hour gap only if the report meets every gate. Keep two-person feel/balance, two-machine networking, firewall/NAT/jitter, physical power-loss, and subjective audio/VFX acceptance open.

Evidence: `fire_champion_continuous_soak_final_3h_20260719-r1.txt` passed after 10,802.79 seconds and 464 completed matches with 463/463 confirmed restarts, role/court masks 15/15/7, 1,792 bytes peak allocation growth, unchanged profile files, restored in-memory profile, finite/bounded state, and no failure text. `CurrentGapAudit-20260619.md` records the remaining subjective and physical-environment boundaries.

- [x] **Step 2: Package and verify**

Preserve prior checkpoints. Require the Windows ZIP to contain the EXE and `Assembly-CSharp.dll`; require the source ZIP to contain the new QA adapter, soak modules, approved art sources, plans, provenance, and gap audit; exclude caches, builds, user records, and temporary directories. Record SHA-256 hashes.

Evidence: the timestamped Windows ZIP contains 146 non-empty Player files including `FireChampion.exe` and `Assembly-CSharp.dll`; the source ZIP contains 315 non-empty files including the QA adapters, real two-Player runner, profiler recorder module, soak modules, approved masters and animation sheets, plans, provenance, and gap audit. Both archives have zero excluded-path matches and are recorded with SHA-256 hashes in `../outputs/LATEST_BUILD.txt`.

- [x] **Step 3: Final review**

Run `git diff --check`, scan final logs/reports, confirm no unchecked plan steps, and confirm no Unity, FireChampion, or crash-handler process remains.

Evidence: standard `git diff --check` returned exit code 0 (line-ending conversion warnings only); all seven final Player reports have zero negative gates; the final validator/build/Player log set has zero fatal-marker matches; and no Unity, FireChampion, or UnityCrashHandler64 process remained.
