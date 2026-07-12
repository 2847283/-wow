# Performance Evidence Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce a low-overhead Player performance report that separates startup warmup from measurement, reports useful frame-time percentiles and memory growth, and states whether the sample was eligible as visible rendering evidence.

**Architecture:** Add a Unity-independent histogram/result module for bounded-memory aggregation and deterministic report formatting. Keep command-line parsing and coroutine sampling in `FireChampionQaPerformance`, then validate parser and percentile behavior from the existing editor validator. The game only keeps its existing one-line coroutine integration.

**Tech Stack:** Unity 6000.4, C#, Unity Profiler memory counters, existing batchmode validator/build/Player QA flow.

---

### Task 1: Add bounded frame-time metrics

**Files:**
- Create: `Assets/Scripts/FireChampionPerformanceMetrics.cs`
- Create: `Assets/Scripts/FireChampionPerformanceMetrics.cs.meta`

- [ ] **Step 1: Add a deterministic histogram**

Implement `FireChampionFrameTimeMetrics` with 0.25 ms buckets through 250 ms, plus counters for all frames, frames above 33.333 ms, frames above 100 ms, total frame time, best/worst frame, and focused frames. `Observe(float frameSeconds, bool focused)` ignores non-finite/non-positive samples. `Percentile(double ratio)` walks the histogram and returns the matching bucket upper bound, while overflow returns the observed worst frame.

- [ ] **Step 2: Add a report result**

Implement `FireChampionQaPerformanceResult` in the same file. It stores warmup/target/measured duration, metrics, start/end allocated and GC memory, screen size, focus ratio, graphics device, fullscreen mode, frame target, and vSync count. `FinalizeAssessment()` sets:

```csharp
durationReached = measuredDurationSeconds >= targetDurationSeconds;
enoughFrames = frameCount >= Math.Max(30, targetDurationSeconds * 30.0);
sampleEligible = focusRatio >= 0.8 && screenWidth >= 640 && screenHeight >= 360 && graphicsDevice != "Null";
budgetPassed = p95FrameMs <= 20.0 && p99FrameMs <= 34.0 && severeFrameCount <= Math.Max(2, (int)Math.Ceiling(targetDurationSeconds * 0.2));
passed = durationReached && enoughFrames && finiteMetrics && sampleEligible && budgetPassed;
```

`BuildReport()` must emit UTF-8-friendly `key=value` lines and an explicit `failure=` reason when the sample is hidden/unfocused or exceeds the budget.

- [ ] **Step 3: Keep the module allocation-bounded**

The histogram must use a fixed `int[]` and must not append one item per frame. This keeps hidden/unfocused runs from allocating hundreds of thousands of samples.

### Task 2: Upgrade the Player sampler

**Files:**
- Modify: `Assets/Scripts/FireChampionQaPerformance.cs`

- [ ] **Step 1: Add warmup parsing**

Add `-firechampion-qa-perf-warmup`, default `2.0`, normalized to `0..30` seconds. Preserve the existing report, duration, and exit flags.

- [ ] **Step 2: Separate warmup and measurement**

In `RunAndMaybeQuit`, spend the configured warmup using `Time.unscaledDeltaTime` without recording frames. Capture memory baselines after warmup, then feed each measured frame into `FireChampionFrameTimeMetrics.Observe(Time.unscaledDeltaTime, Application.isFocused)` until the target duration is reached.

- [ ] **Step 3: Write the richer report**

Populate `FireChampionQaPerformanceResult` with `Screen`, `SystemInfo.graphicsDeviceType`, `QualitySettings.vSyncCount`, and memory counters; call `FinalizeAssessment()` and write `BuildReport()` with `Encoding.UTF8`. Keep the existing automatic quit behavior.

### Task 3: Add validator coverage

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`

- [ ] **Step 1: Validate CLI parsing**

Extend the existing performance parser assertion with:

```csharp
FireChampionQaPerformance.WarmupArgumentName, "3.5"
```

Require `Mathf.Abs(performance.warmupSeconds - 3.5f) < 0.001f`.

- [ ] **Step 2: Validate percentile and report behavior**

Create synthetic metrics with 80 frames at 10 ms, 15 at 20 ms, and 5 at 50 ms. Require 100 frames, 5 long frames, zero severe frames, P50 near 10 ms, P95 near 20 ms, and P99 near 50 ms. Build one eligible result and one unfocused result; require the first to pass and the second to fail with `sampleEligible=false` in its report.

- [ ] **Step 3: Run the project validator**

Run:

```powershell
& 'F:\Unity\Editor\Unity.exe' -batchmode -nographics -quit -projectPath 'F:\东西\智能体\项目\ai小玩意\FireChampionUnity' -executeMethod FireChampionProjectValidator.ValidateOrThrow -logFile 'F:\东西\智能体\项目\ai小玩意\outputs\unity-performance-evidence-validator-20260712.log'
```

Expected: performance metric assertions and `Fire Champion project validation passed`, return code 0.

### Task 4: Build and run visible Player QA

**Files:**
- Modify after successful evidence: `docs/CurrentGapAudit-20260619.md`
- Modify after successful evidence: `outputs/LATEST_BUILD.txt`

- [ ] **Step 1: Build Windows x64**

Run `BuildFireChampion.BuildWindowsExe` in Unity batchmode and require `Build Finished, Result: Success`.

- [ ] **Step 2: Run a visible 1280x720 auto-match sample**

Launch the Player with `-firechampion-qa-screen auto-match`, a 2-second warmup, a 30-second measurement, report path under `outputs`, and automatic exit. Do not hide the Player window. Require `sampleEligible=true`, `passed=true`, P95/P99 values, memory deltas, and no remaining Player process.

- [ ] **Step 3: Preserve evidence boundaries**

Document the report as a 30-second visible-window automated baseline, not a full Unity Profiler capture or low-end hardware certification. Keep multi-hour soak and full Profiler budgets in the remaining-risk list.

- [ ] **Step 4: Refresh packages**

Regenerate dated Windows/source zips under `F:\东西\智能体\项目\ai小玩意\outputs`, verify contents/exclusions and SHA256 hashes, then update `LATEST_BUILD.txt`.
