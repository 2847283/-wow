# Fire Champion Character Animation Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the four static character cutouts with approved four-state sprite-sheet animation while preserving current physics, collisions, scoring, AI, balance, cosmetics, VFX, and direct-IP compatibility.

**Architecture:** Keep gameplay state authoritative in `PlayerActor`, add a small deterministic presentation-state selector, and load one role-keyed 4x4 texture sheet per character with the existing cutout as fallback. `FireChampionMatchRenderer` draws one UV cell at the existing foot anchor, mirrors it by facing, and renders a separate racket at `RacketPosition` for clean animation sheets and the procedural fallback; legacy cutouts retain their single baked racket. Direct-IP snapshots append optional animation fields after the existing 42 fields so older packets remain readable; clients without the extension derive a safe idle/airborne fallback.

**Tech Stack:** Unity 6000.4, C#, IMGUI, `Texture2D`, `GUI.DrawTextureWithTexCoords`, `JsonUtility`, Unity editor validation, Windows x64 Player QA.

---

### Task 1: Approve and import animation source assets

**Files:**
- Reference: `docs/CharacterMasterAssetPrompts-20260718.md`
- Create: `Assets/Resources/FireChampion/Characters/Masters/character_core_master_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Masters/character_dash_master_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Masters/character_heavy_master_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Masters/character_trick_master_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Animations/character_core_animation_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Animations/character_dash_animation_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Animations/character_heavy_animation_v1.png`
- Create: `Assets/Resources/FireChampion/Characters/Animations/character_trick_animation_v1.png`
- Modify: `Assets/Resources/FireChampion/ASSET_SOURCES.md`

- [x] **Step 1: Obtain explicit approval for all four 512x512 masters**

Show CORE, DASH, HEAVY, and TRICK together. Confirm strict side view, complete feet, stable proportions, role readability, clean transparent edges, and absence of racket, shadow, icon, text, trails, or skill VFX. Do not generate animation sheets before this approval.

- [x] **Step 2: Generate one 1024x1024 4x4 sheet per approved master**

Every cell is 256x256 with foot anchor `(128, 232)`. Rows are fixed: idle, footwork, airborne, swing. Columns are chronological frames. Generate each role in a separate worker from its approved master; reject sheets with anatomy, costume, palette, outline, scale, or anchor drift.

- [x] **Step 3: Verify file mechanics before Unity import**

Run the 2D asset inspection helper on every PNG. Require RGBA, exact dimensions, transparent corners, non-empty alpha bounds, no clipped feet/hair/hands, and consistent per-cell foot placement. Move raw chroma-key sources to project-root `ArtSources/FireChampion/Characters/Masters` or `ArtSources/FireChampion/Characters/Animations` so Unity does not include them in runtime Resources; runtime resource paths contain final transparent PNGs only.

- [x] **Step 4: Record provenance and authored constraints**

Add the generated filenames, date, prompt brief, project ownership, and runtime use to `ASSET_SOURCES.md`. State that the four old `character_*_cutout.png` files remain compatibility fallbacks.

### Task 2: Add role-keyed animation asset loading

**Files:**
- Create: `Assets/Scripts/FireChampionCharacterAnimationAssets.cs`
- Modify: `Assets/Scripts/FireChampionCharacterAssets.cs`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Define the sheet contract**

Add constants `SheetSize = 1024`, `CellSize = 256`, `Columns = 4`, `Rows = 4`, and `FootAnchor = new Vector2(128, 232)`. Define required Resources paths for CORE, DASH, HEAVY, and TRICK and map by normalized role code instead of relying only on roster array order.

- [x] **Step 2: Load sheets without removing cutout fallback**

`FireChampionCharacterAnimationAssets.Load()` loads all sheets once. Expose `Sheet(string roleCode)` and `HasSheet(string roleCode)`. Keep `FireChampionCharacterAssets.Cutout(int)` unchanged until the animated renderer has passed QA.

- [x] **Step 3: Validate dimensions and lookup behavior**

Extend `FireChampionProjectValidator` to require all four runtime sheets, exact 1024x1024 dimensions, readable texture access where required by the validator, bilinear filtering, clamp wrapping, alpha transparency, and successful lookup for mixed-case role codes. Assert unknown roles return null and therefore use the cutout fallback.

### Task 3: Add deterministic animation-state selection

**Files:**
- Create: `Assets/Scripts/FireChampionCharacterAnimator.cs`
- Modify: `Assets/Scripts/FireChampionRuntimeTypes.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Define presentation-only state**

Add `FireChampionCharacterAnimationState` with `Idle = 0`, `Footwork = 1`, `Airborne = 2`, and `Swing = 3`. Add `visualMoveDirection` to `PlayerActor`; set it from `input.horizontal` in `UpdatePlayer` and reset it in `ResetForPoint`. It must not affect movement, facing, collision, AI, shot selection, or scoring.

- [x] **Step 2: Define data-driven playback tuning**

Add `BalanceCharacterAnimationTuning characterAnimation` under `BalanceVisualTuning` with `idleFps`, `footworkFps`, sprite world/pixel size limits, airborne thresholds, and `swingHandOffsetX/Y`. Normalize invalid values from defaults and serialize explicit values in `fire_champion_balance.json`.

- [x] **Step 3: Implement precedence and frame rules**

`FireChampionCharacterAnimator.Evaluate` uses this strict precedence: active `swingTimer` selects Swing; not grounded selects Airborne; non-zero `visualMoveDirection` selects Footwork; otherwise Idle. Idle and Footwork loop over four frames from `courtPhase`; Airborne maps normalized vertical velocity to takeoff/rise/apex/fall; Swing maps the remaining `swingTimer / swingPoseTimer` to ready/contact/follow-through/recovery without looping.

- [x] **Step 4: Make UV output pure and testable**

Expose a pure `FrameRect(state, frame)` returning a bottom-left Unity UV rect. Assert all 16 rects are unique, remain within 0..1, and map image row 0 to the authored top row by converting top-origin asset rows to Unity bottom-origin UV coordinates.

- [x] **Step 5: Validate state precedence and finite outputs**

Add validator cases for idle, moving, rising, apex/falling, and swing. Require frame indices 0..3, finite pose values, swing precedence over airborne, and stable results at zero or invalid FPS values after normalization.

### Task 4: Preserve animation state over direct-IP snapshots

**Files:**
- Modify: `Assets/Scripts/FireChampionRuntimeTypes.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Scripts/FireChampionNetworkLoopbackQa.cs`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Append an optional animation extension**

After the existing 42 snapshot fields, append `leftVy`, `leftGrounded`, `leftSwingTimer`, `leftVisualMoveDirection`, `rightVy`, `rightGrounded`, `rightSwingTimer`, and `rightVisualMoveDirection`. Add `hasAnimationState`; do not reorder or reinterpret any existing field.

- [x] **Step 2: Decode both old and new packets**

Keep the current minimum packet lengths. Parse the extension only when all 50 fields are present. For a legacy packet, infer grounded from `y <= GroundY + 0.01`, set `vy` and swing timers to zero, and derive no footwork signal. Malformed partial extensions must fail decode instead of leaving mixed state.

- [x] **Step 3: Capture and apply authoritative presentation fields**

Populate the extension in `CaptureSnapshot`. In `ApplySnapshot`, apply it only when `hasAnimationState`; otherwise use the legacy fallback. Clamp timers to non-negative values and move direction to -1..1.

- [x] **Step 4: Prove protocol compatibility**

Extend loopback QA with: current 42-field packet decode, new 50-field round trip, malformed 43-49 field rejection, and host/client observation that jump, swing, and footwork states match. Keep ping/pong and match-state checks unchanged.

### Task 5: Render animated bodies and a separate racket layer

**Files:**
- Modify: `Assets/Scripts/FireChampionMatchRenderer.cs`
- Modify: `Assets/Scripts/FireChampionWorldSceneRenderer.cs`
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Pass animation assets through the render context**

Load `FireChampionCharacterAnimationAssets` once with the existing character assets, store it in `FireChampionWorldRenderContext`, and dispose no Unity-owned Resources textures manually.

- [x] **Step 2: Draw one stable cell from the sheet**

Replace the whole-cutout draw call only when a sheet exists. Build the screen rect from `spriteHeightWorld * context.scale`, preserve the authored foot anchor at the current `foot` position, apply the existing `FireChampionCharacterMotion` matrix, and draw the selected UV with `GUI.DrawTextureWithTexCoords`. Mirror around the same foot-anchored rect when facing left. Restore `GUI.matrix` and `GUI.color` on every path.

- [x] **Step 3: Keep current fallbacks intact**

Fallback order is animated sheet, old static cutout, then procedural body. Existing shadows, role skill overlays, swing arcs, cosmetics, court rendering, shuttle rendering, and collision geometry remain unchanged.

- [x] **Step 4: Draw the racket for authored art**

Move racket rendering out of the procedural-body-only branch. Use the authoritative `racketWorldPosition` for the head, a data-driven hand offset from the foot for the handle start, and the existing racket radii/colors. Draw exactly one racket for sheet and cutout paths; keep the procedural arm/body fallback but prevent duplicate rackets.

- [x] **Step 5: Validate layout and GUI state restoration**

Add assertions for foot-anchor math at 960x540 and 1280x720, left/right mirroring, UV bounds, explicit racket presence for authored sprites, no duplicate procedural racket, and GUI matrix restoration after every player draw.

### Task 6: Unity build and visual regression QA

**Files:**
- Modify: `Assets/Editor/FireChampionQaCapture.cs` if role/state capture options are missing
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `README.md`
- Modify: `outputs/LATEST_BUILD.txt`

- [x] **Step 1: Run editor validation and script compilation**

Run:

```powershell
& 'F:\Unity\Editor\Unity.exe' -batchmode -nographics -quit -projectPath 'F:\东西\智能体\项目\ai小玩意\FireChampionUnity' -executeMethod FireChampionProjectValidator.ValidateOrThrow -logFile 'F:\东西\智能体\项目\ai小玩意\outputs\unity-character-animation-validator-20260718.log'
```

Require exit code 0 and no `Exception`, `NullReferenceException`, compile error, missing resource, snapshot decode failure, or validator error.

- [x] **Step 2: Capture all roles and animation states**

Create deterministic screenshots for CORE, DASH, HEAVY, and TRICK in idle, footwork, airborne, and swing states at 1280x720. Add one 960x540 local-PvP capture and one network-client capture. Inspect for stable feet, correct mirroring, consistent scale, visible racket, complete limbs, no baked background, no clipping, and no UI overlap.

- [x] **Step 3: Run gameplay and performance regressions**

Run quick match, local PvP, tutorial, tournament, and direct-IP loopback QA. Repeat the existing 30-second performance sample and 60-second stability sample. Require no scoring, collision, AI, input, save-path, or network regressions and maintain the established frame-time thresholds.

- [x] **Step 4: Build and package Windows x64**

Run `BuildFireChampion.BuildWindows64`, smoke-launch the Player, close all Unity/Player processes, create dated Windows and Unity-project zips under `F:\东西\智能体\项目\ai小玩意\outputs`, calculate SHA256, and update `LATEST_BUILD.txt` with exact evidence paths.

- [x] **Step 5: Record remaining acceptance work honestly**

Update the gap audit with the final asset set, protocol extension, validator results, screenshots, performance logs, and package hashes. Keep two-person local play, two physical-machine direct-IP testing, and multi-hour soak listed as outstanding until they are actually performed.
