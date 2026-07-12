# Atomic Profile Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prevent interrupted or corrupt profile writes from erasing player progress, and recover the last valid profile automatically.

**Architecture:** Add a focused text-file persistence helper that writes through a flushed temporary file, rotates a valid backup, and restores the primary from backup when validation fails. Keep Unity JSON ownership in `ProfileStore`; integrate through small calls and prove the behavior with the existing isolated validator and Player settings-save QA.

**Tech Stack:** Unity 6000.4, C#, `System.IO`, `JsonUtility`, Unity batchmode validator/build.

---

### Task 1: Atomic text persistence module

**Files:**
- Create: `Assets/Scripts/FireChampionAtomicFileStore.cs`
- Create: `Assets/Scripts/FireChampionAtomicFileStore.cs.meta`

- [x] **Step 1: Define the failing acceptance cases**

The project validator must eventually prove that a normal save creates a primary and `.bak`, that a truncated primary loads from `.bak`, that the primary is repaired, and that stale `.tmp` files are removed.

- [x] **Step 2: Implement flushed temp writes and backup rotation**

Implement `WriteTextWithBackup(path, contents, out failure)` with `FileStream.Flush(true)`, `File.Replace` when a primary exists, a conservative copy/move fallback, and best-effort temp cleanup.

- [x] **Step 3: Implement validated primary/backup reads**

Implement `TryReadValidatedText(path, validator, out text, out recovered, out failure)`. Try the primary first, then `.bak`; when backup succeeds, repair the primary without overwriting the known-good backup.

### Task 2: ProfileStore integration

**Files:**
- Modify: `Assets/Scripts/ProfileData.cs`

- [x] **Step 1: Route saves through the atomic module**

Serialize with `JsonUtility.ToJson`, reject null data, and report useful Chinese status text.

- [x] **Step 2: Route loads through validated recovery**

Use a JSON validation callback that requires a non-null `ProfileData`, normalize missing key bindings, expose whether the latest load used backup recovery, and only return a new profile when neither primary nor backup is valid.

### Task 3: Automated recovery evidence

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`
- Modify: `Assets/Scripts/FireChampionSettingsSaveReloadQa.cs`

- [x] **Step 1: Extend isolated project validation**

Save a complete fixture, corrupt the primary, load and verify the fixture from backup, delete the backup, reload the repaired primary, and confirm `.tmp` cleanup.

- [x] **Step 2: Extend Player settings-save report**

Include `backupCreated`, `corruptionRecoverySucceeded`, and `primaryRepairSucceeded` in the report and in its `Passed` gate.

- [x] **Step 3: Run validation and Player QA**

Run Unity batchmode project validation/build, then the built Player settings-save QA. Expected: validator return code 0 and report fields `passed=true`, `corruptionRecoverySucceeded=true`, `primaryRepairSucceeded=true`.

### Task 4: Documentation and packaging

**Files:**
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `../outputs/LATEST_BUILD.txt`

- [x] **Step 1: Document recovery guarantees and residual limits**

Record the temp/backup behavior, isolated evidence paths, and the remaining need for real power-loss testing.

- [x] **Step 2: Regenerate source and Windows packages**

Build fresh zip files under `outputs`, exclude runtime player records and Unity `Library`, then record SHA-256 hashes.
