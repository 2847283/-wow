# Fire Champion Asset Sources

This file records the source, license status, and runtime use of art/audio resources that ship with the Unity project.

## Current Included Assets

| Folder | Files | Source | License / Use | Runtime use |
| --- | --- | --- | --- | --- |
| `Assets/Resources/FireChampion/UI` | `logo_fire_champion.png`, `role_core.png`, `role_dash.png`, `role_heavy.png`, `role_trick.png`, `court_dojo.png`, `court_rooftop.png`, `court_future.png` | Original procedural PNG drawings generated for this project on 2026-06-18. Not downloaded from the web and not copied from third-party art. | Project-owned original prototype art. Cosmetic/UI use only. | Loaded by `FireChampionUiAssets` through `Resources.Load<Texture2D>("FireChampion/UI/<name>")`; court badges are used in menu previews and as subtle in-match backdrop theme art. |
| `Assets/Resources/FireChampion/Courts` | `court_dojo_background.png`, `court_rooftop_background.png`, `court_future_background.png` | Original deterministic 1280x720 PNG drawings generated for this project on 2026-06-27. Not downloaded from the web and not copied from third-party art. | Project-owned original prototype court art. Visual presentation only. | Loaded by `FireChampionCourtAssets` through `Resources.Load<Texture2D>("FireChampion/Courts/<name>")`; rendered as full-scene match backgrounds with procedural fallback. |
| `Assets/Resources/FireChampion/Characters` | `character_core_cutout.png`, `character_dash_cutout.png`, `character_heavy_cutout.png`, `character_trick_cutout.png` | Original deterministic transparent PNG drawings generated for this project on 2026-06-28 with local drawing code. Not downloaded from the web, not copied from third-party art, and not produced from a copyrighted reference. | Project-owned original prototype character art. Visual presentation only. | Loaded by `FireChampionCharacterAssets` through `Resources.Load<Texture2D>("FireChampion/Characters/<name>")`; retained as the first fallback when an animation sheet is unavailable. Procedural anatomy is the final fallback. |
| `Assets/Resources/FireChampion/Characters/Masters` | `character_core_master_v1.png`, `character_dash_master_v1.png`, `character_heavy_master_v1.png`, `character_trick_master_v1.png` | Original AI-generated 512x512 RGBA character masters created for this project on 2026-07-18 from the approved role brief in `docs/CharacterMasterAssetPrompts-20260718.md`. No web image or copyrighted character reference was used. The user approved all four masters before animation generation. | Project-owned original game art. Visual presentation only. | Retained as the approved clean role references and source-of-truth for future animation or portrait work; runtime play uses the derived animation sheets below. |
| `Assets/Resources/FireChampion/Characters/Animations` | `character_core_animation_v1.png`, `character_dash_animation_v1.png`, `character_heavy_animation_v1.png`, `character_trick_animation_v1.png` | Original AI-generated character motion poses created on 2026-07-18 from the approved masters and prompt contract, then deterministically normalized by `Tools/normalize_character_animation_sheet.py` into exact 1024x1024 RGBA 4x4 sheets with 256x256 cells and transparent borders. Unedited chroma-key generation outputs are archived under project-root `ArtSources/FireChampion/Characters`. | Project-owned original game art. Visual presentation only; the sheets do not change physics, hitboxes, stats, AI, or scoring. | Loaded by `FireChampionCharacterAnimationAssets`; rows are idle, footwork, airborne, and swing. `FireChampionCharacterAnimator` selects frames, `FireChampionMatchRenderer` foot-anchors and mirrors the cell, and a separate runtime racket remains aligned to the authoritative hit position. Legacy cutouts and procedural bodies remain fallbacks. |
| `Assets/Resources/FireChampion/VFX` | `vfx_hit_sweet.png`, `vfx_hit_solid.png`, `vfx_smash_trail.png`, `vfx_dash_burst.png`, `vfx_trick_spin.png`, `vfx_score_burst.png` | Original transparent PNG drawings generated for this project on 2026-06-27 with deterministic local drawing code. Not downloaded from the web, not copied from third-party art, and not produced from a copyrighted reference. | Project-owned original prototype VFX art. Visual feedback only. | Loaded by `FireChampionVfxAssets` through `Resources.Load<Texture2D>("FireChampion/VFX/<name>")`; rendered by `FireChampionVfxRenderer` with procedural fallback effects still present. |
| `Assets/Resources/FireChampion/Audio` | `sfx_serve.wav`, `sfx_hit_normal.wav`, `sfx_hit_smash.wav`, `sfx_skill.wav`, `sfx_ultimate.wav`, `sfx_score_left.wav`, `sfx_score_right.wav` | Original generated WAV cues created for this project on 2026-06-27 with deterministic local synthesis. Not downloaded from the web and not copied from third-party samples. | Project-owned original prototype audio. Feedback only. | Loaded by `FireChampionAudioAssets` through `Resources.Load<AudioClip>("FireChampion/Audio/<name>")`; the existing `ToneAudioPlayer` synthesized tone path remains as fallback. |
| `Assets/Resources/FireChampion/Fonts` | `NotoSansSC-Regular.otf`, `NotoSansSC-LICENSE.txt`, `fire_champion_font_glyphs.txt` | `NotoSansSC-Regular.otf` and its license were downloaded on 2026-07-14 from the official Noto CJK repository: `https://github.com/notofonts/noto-cjk/tree/main/Sans/SubsetOTF/SC` and `https://github.com/notofonts/noto-cjk/blob/main/Sans/LICENSE`. The glyph warmup list is project-authored from runtime Chinese strings. | Noto Sans SC is distributed under SIL Open Font License 1.1. Font SHA256: `FAA6C9DF652116DDE789D351359F3D7E5D2285A2B2A1F04A2D7244DF706D5EA9`; license SHA256: `6A73F9541C2DE74158C0E7CF6B0A58EF774F5A780BF191F2D7EC9CC53EFE2BF2`; glyph list SHA256: `F1B0445544E974A1360035EFDFB6A112B2A52FC33432260639FB871DD560EDC6`. | Loaded by `FireChampionFontAssets`; `FireChampionGuiTheme` binds it to all IMGUI styles and startup warmup requests the known runtime glyph set at the used sizes before the first screen is drawn. |

## Current Runtime Procedural Art

These visuals are drawn by code and do not reference external image assets:

- Animated-sheet body transforms and grounded shadows in `FireChampionCharacterMotion`; the runtime racket, swing arcs, and skill overlays remain procedural presentation layers. Legacy cutouts are used when a role sheet is unavailable, and procedural limbs/body remain the final fallback.
- Shuttle and trail in `FireChampionMatchRenderer.DrawShuttle`.
- Court surface, net, court lines, and procedural fallback backdrops in `FireChampionMatchRenderer`; the backdrop can also layer in the selected court badge PNG when full-scene court art is unavailable.
- Score HUD panels, role labels, network status, and energy bars in `FireChampionHudRenderer`.
- Hit, smash, score, and skill fallback VFX in `FireChampionVfxSystem` / `FireChampionVfxRenderer` through `FireChampionGuiDrawing`; these remain available if the PNG VFX resources fail to load.
- Remaining screen-space menu/overlay panels and input chips in `FireChampionGame` through `FireChampionGuiDrawing`.
- Rounded menu controls, text fields, sliders, scrollbars, dark information panels, and high-contrast variants generated in memory by `FireChampionGuiTheme` from the project-owned `gameplay.visuals.uiTheme` palette. These textures do not use third-party images; the bundled OFL font is documented in the included-assets table above.
- Synthesized fallback tones in `ToneAudioPlayer`; these remain available if the WAV audio resources fail to load.

## Source Policy

- Web assets must only be added when the source page has clear license terms that allow the intended use.
- For every web asset, add the original URL, author, license, download date, and any required attribution to this file before the asset is referenced by code.
- Generated assets must include the generation date, prompt/brief document, output file names, and whether any manual edits were made.
- Cosmetic assets must not alter gameplay stats, collision, speed, energy, hit radius, AI behavior, or scoring rules.
- Keep runtime-loadable assets under `Assets/Resources/FireChampion/<category>` with lowercase snake_case file names.

## Planned Asset Folders

| Folder | Planned contents | Status |
| --- | --- | --- |
| `Assets/Resources/FireChampion/Characters` | Approved masters and role animation sheets for CORE, DASH, HEAVY, and TRICK, with legacy cutout and procedural fallbacks. | Completed on 2026-07-18: four approved 512x512 masters and four normalized 1024x1024 4x4 sheets are integrated with idle, footwork, airborne, and swing states. |
| `Assets/Resources/FireChampion/Courts` | Full-scene court backgrounds for dojo, rooftop, and future court. | Initial project-owned deterministic PNG pass generated and integrated on 2026-06-27; future polish can replace these files without changing gameplay logic. |
| `Assets/Resources/FireChampion/VFX` | Transparent hit sparks, smash trails, score burst, and skill auras. | Initial project-owned PNG pass generated and integrated on 2026-06-27; future polish can replace these files without changing gameplay logic. |
| `Assets/Resources/FireChampion/Audio` | Serve, hit, smash, score, skill, and ultimate short WAV cues. | Initial project-owned WAV pass generated and integrated on 2026-06-27; synthesized tones remain as fallback. |
| `Assets/Resources/FireChampion/Fonts` | Licensed Simplified Chinese UI font, license text, and deterministic startup glyph warmup list. | Official Noto Sans SC Regular integrated on 2026-07-14 under SIL OFL 1.1; Unity validation, 1.5-second Player captures, 30-second visible performance, and 60-second stability QA passed. |

## Next Approved-Needed Brief

The licensed Chinese UI-font pass and four-role animation pass are complete. Any next authored-art pass, such as higher-fidelity court backgrounds, additional hit/smash VFX frames, or expanded role-specific attack animations, should receive a separate brief and approval before generation.
