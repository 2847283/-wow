# Unified UI Theme Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the remaining Unity-default IMGUI controls with one data-driven Fire Champion theme, preserve role-icon color, and prove readability across menu, settings, network, and match overlays.

**Architecture:** Add UI palette and control dimensions to the existing balance JSON, then let one disposable `FireChampionGuiTheme` build normal/high-contrast `GUISkin` instances once from the default skin. Apply the chosen skin at the start of `FireChampionGame.OnGUI`; individual renderers keep their commands and actions, while the main-menu info card consumes the same palette and restores only `GUI.contentColor`.

**Tech Stack:** Unity 6000.4, C#, IMGUI/GUILayout, `JsonUtility`, procedural 9-slice textures, editor validator, Windows x64 Player QA.

---

### Task 1: Add data-driven UI theme tuning

**Files:**
- Modify: `Assets/Scripts/FireChampionBalanceConfig.cs`
- Modify: `Assets/Resources/FireChampion/Data/fire_champion_balance.json`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Define and normalize the theme contract**

Add `BalanceUiThemeTuning uiTheme` to `BalanceVisualTuning`. The contract contains primary/muted text, info-panel, control, input, accent, track and thumb colors plus font sizes, padding, radius, border and slider dimensions.

```csharp
[Serializable]
public sealed class BalanceUiThemeTuning
{
    public BalanceColor textPrimary;
    public BalanceColor textMuted;
    public BalanceColor infoPanel;
    public BalanceColor controlNormal;
    public BalanceColor controlHover;
    public BalanceColor controlActive;
    public BalanceColor fieldNormal;
    public BalanceColor accentPrimary;
    public BalanceColor accentSecondary;
    public BalanceColor sliderTrack;
    public int labelFontSize = 18;
    public int buttonFontSize = 17;
    public int textFieldFontSize = 16;
    public int cornerRadius = 4;
    public int borderWidth = 1;
    public int horizontalPadding = 12;
    public int verticalPadding = 6;
    public int sliderThumbWidth = 16;
    public int sliderThumbHeight = 22;
    public void Normalize(BalanceUiThemeTuning defaults);
}
```

- [x] **Step 2: Author the palette in JSON**

Use neutral charcoal controls, warm-gold primary accent, cyan secondary accent, and white text. All colors must have positive alpha; font sizes must remain 12-28, radius 0-8, border 1-3, and slider dimensions large enough for mouse use.

- [x] **Step 3: Add validator gates**

```csharp
Require(errors, ui.labelFontSize >= 12 && ui.labelFontSize <= 28, "UI theme label font size is out of range.");
Require(errors, FireChampionGuiTheme.ContrastRatio(ui.textPrimary.ToColor(Color.white), ui.infoPanel.ToColor(Color.black)) >= 4.5f, "UI theme info-card contrast is too low.");
Require(errors, FireChampionGuiTheme.ContrastRatio(ui.textPrimary.ToColor(Color.white), ui.controlNormal.ToColor(Color.black)) >= 4.5f, "UI theme control contrast is too low.");
```

### Task 2: Build the reusable IMGUI theme

**Files:**
- Create: `Assets/Scripts/FireChampionGuiTheme.cs`
- Test: `Assets/Editor/FireChampionProjectValidator.cs`

- [x] **Step 1: Add pure color and contrast helpers**

```csharp
public static float ContrastRatio(Color foreground, Color background);
public static Color InfoPanelColor(BalanceUiThemeTuning tuning, bool highContrast);
public static Color InfoTextColor(BalanceUiThemeTuning tuning, bool highContrast);
```

- [x] **Step 2: Build skins once**

`Apply` clones the default skin only on first use, creates normal/high-contrast 9-slice textures, styles labels/buttons/boxes/text fields/text areas/sliders/scrollbars, then assigns `GUI.skin` without allocating textures on later frames.

```csharp
public void Apply(GUISkin source, BalanceUiThemeTuning tuning, bool highContrast)
{
    if (regularSkin == null)
    {
        regularSkin = BuildSkin(source, tuning, false);
        highContrastSkin = BuildSkin(source, tuning, true);
    }
    GUI.skin = highContrast ? highContrastSkin : regularSkin;
}
```

- [x] **Step 3: Dispose owned Unity objects**

`Dispose` destroys both cloned skins and every generated texture. `FireChampionGame.OnDestroy` calls it before the QA early return.

### Task 3: Integrate the theme without changing commands

**Files:**
- Modify: `Assets/Scripts/FireChampionGame.cs`
- Modify: `Assets/Scripts/FireChampionMainMenuRenderer.cs`
- Modify: `Assets/Scripts/FireChampionNetworkMenuRenderer.cs`

- [x] **Step 1: Apply the theme at the start of OnGUI**

```csharp
guiTheme.Apply(GUI.skin, gameplay.visuals.uiTheme, profile != null && profile.highContrast);
```

Remove the scattered direct font-size mutations because the cloned skin owns those values.

- [x] **Step 2: Give the info card the shared theme contract**

Add `uiTheme` and `highContrast` to `FireChampionMainMenuContext`; pass them from `FireChampionGame.DrawMainMenu`.

- [x] **Step 3: Preserve role icon color and unify the card**

Draw the info panel with `FireChampionGuiTheme.InfoPanelColor`, outline it with the selected role accent, set `GUI.contentColor` rather than `GUI.color`, and restore the previous content color after the scroll view. This fixes the black-tinted role icons without touching role resources.

- [x] **Step 4: Keep every network command reachable**

Replace the fixed 470px network content area with a responsive panel and scroll view. Persist `networkMenuScroll` in `FireChampionGame`; at 1280x720 the full form should fit, while 960x540 must scroll to the return button without changing Host/Join/MainMenu actions.

### Task 4: Verify compile, behavior, and visual states

**Files:**
- Modify: `Assets/Editor/FireChampionProjectValidator.cs`
- Modify: `README.md`
- Modify: `docs/CurrentGapAudit-20260619.md`
- Modify: `Assets/Resources/FireChampion/ASSET_SOURCES.md`

- [x] **Step 1: Run static checks**

Run `git diff --check` and search for remaining direct `GUI.skin.*.fontSize` mutations. Expected: no whitespace errors and theme ownership centralized in `FireChampionGuiTheme`.

- [x] **Step 2: Run Unity validator and Windows build**

Run `BuildFireChampion.BuildWindowsExe`; expected markers include `Fire Champion project validation passed`, `Build Finished, Result: Success`, and `Fire Champion Windows build result: Succeeded`.

- [x] **Step 3: Capture the visual matrix**

Capture main menu at 960x540 and 1280x720, network at 1280x720, settings top at 960x540, and network waiting at 1280x720. Inspect text fit, icon color, control-state consistency, scrollbar/thumb visibility, panel overlap, and the recovery button.

- [x] **Step 4: Run Player regression**

Run the 60-second auto-match stability QA and one visible performance sample. Require finite state, normal match progression, no long stall, no process leak, eligible foreground rendering, and no Player error markers.

- [x] **Step 5: Update evidence and packages**

Document that this pass replaces default control chrome but does not claim final authored fonts or animation spritesheets. Rebuild dated Windows/source zips under `F:\东西\智能体\项目\ai小玩意\outputs`, verify package entries, and update `outputs/LATEST_BUILD.txt` with hashes.
