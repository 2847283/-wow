# Fire Champion Art Direction And Asset Briefs - 2026-06-19

## Purpose

The original target asks for a Unity 2D badminton game that should not remain a line-only prototype. The current game has themed court logic, UI icons and badges, full-scene court backgrounds, first-pass VFX sprites and authored audio cues, a licensed bundled Chinese UI font, four approved role masters, and four integrated 4x4 character animation spritesheets. Higher-fidelity court plates, expanded VFX/character frames, and polish-grade audio remain optional future polish.

This document preserves the art direction, production briefs, and implementation history. Asset Brief C completed its approval and integration gate on 2026-07-18; any replacement or expansion pass should receive a new approval rather than reusing the closed gate implicitly.

## Current Visual Direction

- Sport: fast side-view 1v1 badminton with arcade readability.
- Mood: energetic, clean, slightly stylized, not gritty.
- Shape language: readable silhouettes, strong role color accents, broad motion trails, clear shuttle visibility.
- Palette:
  - CORE: white/silver, balanced and clean.
  - DASH: cyan/blue, speed and snap.
  - HEAVY: orange/red, impact and weight.
  - TRICK: violet/lavender, spin and misdirection.
  - Dojo: warm wood, paper lantern gold, dark neutral background.
  - Rooftop: cool blue night, city lights, wind accents.
  - Future court: magenta/cyan neon, dark graphite base.
- Avoid:
  - Photorealism.
  - Busy backgrounds that hide the shuttle.
  - Text inside generated art.
  - Extra limbs, unreadable poses, tiny character details.
  - UI assets that imply paid power or gameplay strength.

## Priority

1. Transparent VFX sprites: highest immediate value for feel, lowest gameplay risk. Initial project-owned PNG pass integrated on 2026-06-27.
2. Full court background plates: high visual impact, no gameplay stat risk. Initial project-owned PNG pass integrated on 2026-06-27.
3. Character animation spritesheets: four approved masters and four normalized 4x4 sheets integrated on 2026-07-18; static cutouts and procedural bodies remain fallbacks.
4. Authored audio: high feel value. Initial project-owned WAV pass integrated on 2026-06-27; later polish can replace these cues.

## Asset Brief A - VFX Sprite Pack

- Category: 2D game VFX raster assets.
- Subtype: Transparent PNG sprite pack.
- Game context: Side-view 2D arcade badminton game, fast racket impacts and readable shuttle movement.
- Use in game: Replace or augment code-drawn hit/score/skill feedback with authored transparent sprites.
- Camera/view: Screen-facing 2D effects, no perspective scene.
- Style: Stylized sports arcade effects, crisp edges, light bloom, limited palette, no text.
- Canvas/size: 256x256 PNG per effect, transparent background.
- Background: Transparent.
- Required content:
  - `vfx_hit_sweet.png`: compact white/gold starburst for perfect timing.
  - `vfx_hit_solid.png`: smaller blue-white impact spark for normal contact.
  - `vfx_smash_trail.png`: orange/red speed slash for HEAVY-style smash.
  - `vfx_dash_burst.png`: cyan forward burst for DASH skill.
  - `vfx_trick_spin.png`: violet spiral feather arc for TRICK spin.
  - `vfx_score_burst.png`: celebratory but non-text score pop.
- Palette/materials: additive-looking glow, feather streaks, racket impact arcs, no hard black outlines.
- Avoid: text, numbers, logos, character bodies, shuttle duplicates, huge opaque blocks.
- References: Current project colors in `Assets/Resources/FireChampion/Data/fire_champion_balance.json`.
- Output count: 6 PNG files.
- Defaults applied: Recommend transparent PNGs first because they improve feel without changing gameplay data.

## Asset Brief B - Court Background Plates

- Category: 2D environment raster assets.
- Subtype: Side-view court background plates.
- Game context: Three existing courts with gameplay modifiers: dojo, rooftop, future court.
- Use in game: Future replacement or layering behind the existing procedural court lines and net.
- Camera/view: Wide 16:9 side-view background, horizon high enough to keep the playable floor readable.
- Style: Stylized 2D sports venue art, clean silhouettes, moderate detail, strong but controlled lighting.
- Canvas/size: Current integrated pass is 1280x720 PNG per court for the Windows prototype; later polish can replace these with 1920x1080 source plates if needed.
- Background: Opaque full-scene background.
- Required content:
  - `court_dojo_bg.png`: indoor wooden dojo, paper lanterns, warm floor, no readable text.
  - `court_rooftop_bg.png`: night rooftop badminton court, city skyline, wind ribbons, no brand signs.
  - `court_future_bg.png`: neon future arena, cyan/magenta lighting, dark graphite court.
- Palette/materials: match current court accent colors; keep the central shuttle area low-detail.
- Avoid: spectators blocking gameplay, text, logos, photoreal buildings, excessive visual noise.
- References: Existing court badges under `Assets/Resources/FireChampion/UI`.
- Output count: 3 PNG files.
- Defaults applied: Use background plates before full tile/sprite integration to reduce gameplay risk.

## Asset Brief C - Role Character Sprite Direction

- Category: 2D character raster assets.
- Subtype: Four side-view gameplay animation spritesheets, preceded by four clean master poses.
- Game context: Four playable role identities: CORE, DASH, HEAVY, TRICK.
- Use in game: Provide the primary animated character presentation while preserving existing collision, movement, racket hit position, scoring, AI, and balance.
- Camera/view: Full-body side view, facing right only; runtime horizontal mirroring supplies the opposite side.
- Style: Stylized clean sports cartoon, readable adult-athlete silhouettes, solid limbs, simple expressive faces, squash/stretch friendly, no thin stick-only limbs.
- Canvas/size:
  - Master phase: one 512x512 transparent right-facing reference pose per role.
  - Animation phase: one 1024x1024 transparent sheet per role, arranged as a fixed 4-column by 4-row grid.
  - Every cell is 256x256 with a fixed foot anchor at `(128,232)`.
- Background: Transparent.
- Required content:
  - CORE: balanced symmetrical stance, white/silver uniform, calm all-rounder silhouette.
  - DASH: slim athletic build, forward lean, cyan/blue accents, lightweight shoes, quick-footwork silhouette.
  - HEAVY: broad muscular build, orange/red accents, strong shoulders, planted power stance.
  - TRICK: lean flexible build, violet/lavender accents, angled posture, deceptive wrist and stance.
- Animation/sheet details:
  - Row 0: idle, 4 looping frames at 6-8 FPS.
  - Row 1: court footwork/movement, 4 looping frames at 10-12 FPS.
  - Row 2: airborne sequence, 4 frames for takeoff, rise, apex, and fall.
  - Row 3: swing/serve, 4 frames for ready, contact, follow-through, and recovery.
  - Skill and ultimate presentation remain separate existing VFX overlays in the minimal pass.
  - Keep a documented hand/racket socket consistent across frames. Recommended integration is a separate runtime racket layer so the visual contact point can match `RacketPosition` exactly.
- Master/reference result: Four clean right-facing masters were approved, then normalized into role-specific 4x4 sheets without baked rackets, role icons, ground shadows, trails, or skill effects.
- Palette/materials: Role accent colors, simple sport uniforms, no sponsor text.
- Avoid: extra fingers/limbs, cropped feet, unreadable hands, baked ground shadows, baked role icons, baked speed lines, baked skill effects, inconsistent body proportions, inconsistent pivots/sockets, photorealism, text, logos, and asymmetrical gear that complicates mirroring.
- References: Current role cutouts plus role descriptions and ability differences in `fire_champion_balance.json`.
- Output count: 4 approved master PNGs and 4 integrated animation-sheet PNGs.
- Defaults applied: Adult human athletes, simple expressive faces, right-facing source art, separate runtime racket, and no gameplay-strength changes.

## Asset Brief D - Authored Audio Direction

- Category: Game audio assets.
- Subtype: Short UI/gameplay SFX.
- Game context: Current runtime uses synthesized cached tones; authored audio would improve impact and polish.
- Use in game: Future replacement or layering over `ToneAudioPlayer`.
- Format: WAV or OGG, mono or stereo, 44.1 kHz, short one-shot clips.
- Required content:
  - Serve tap.
  - Normal hit.
  - Sweet-spot hit.
  - Smash hit.
  - Skill activate.
  - Score confirm.
  - UI select.
- Avoid: spoken words, copyrighted samples, long tails, harsh clipping, inconsistent loudness.
- References: Current cue roles and relative brightness under `gameplay.audio` in `fire_champion_balance.json`.
- Output count: 7 audio clips.
- Defaults applied: Keep synthesized tones as fallback until authored clips are imported and volume-tested.

## Approval Gate

Asset Brief C's gate is closed: the user approved all four role images before sheet integration. For future replacement or expansion assets:

- Choose one brief to start with. Recommended current pass: Asset Brief C - Role Character Sprite Direction.
- Confirm whether to proceed as written or revise style/size/file list.
- After approval, write final image/audio prompts or source-search criteria.
- Save all outputs under the planned `Assets/Resources/FireChampion/<category>` folder.
- Update `Assets/Resources/FireChampion/ASSET_SOURCES.md` with generation prompt/source details before code references the files.

## 2026-06-27 Implementation Note

Asset Brief A now has a first in-project technical-art pass. Six transparent 256x256 PNGs were generated locally under `Assets/Resources/FireChampion/VFX` and loaded through `FireChampionVfxAssets`. The renderer still keeps the procedural VFX as a fallback layer, so missing/replaced PNGs do not change scoring, hit detection, AI, timing, or character stats.

This is not the final polished VFX pack. It is a production-safe bridge from code-only effects to authored raster effects and should be followed by active-rally visual QA and a later style-polish pass if the user wants more painterly or animation-frame-based effects.

Asset Brief D now also has a first in-project generated WAV pass. Seven short cues were created under `Assets/Resources/FireChampion/Audio` and loaded through `FireChampionAudioAssets`. The existing synthesized tone path remains as a fallback, so missing or replaced audio files do not alter gameplay logic.

Asset Brief B now has a first in-project deterministic court-background pass. Three 1280x720 PNGs were created under `Assets/Resources/FireChampion/Courts` and loaded through `FireChampionCourtAssets`. The match renderer draws them as full-scene match backgrounds, then layers gameplay-critical court lines, players, net, shuttle, VFX, and HUD above them. Missing court backgrounds fall back to the existing procedural/backdrop-badge presentation.

## 2026-06-28 Implementation Note

Asset Brief C now has a first in-project deterministic character cutout pass. Four transparent 512x512 PNGs were created under `Assets/Resources/FireChampion/Characters` and loaded through `FireChampionCharacterAssets`. The match renderer draws the selected role cutout as a visual body layer while keeping the existing procedural racket, limb, swing, skill, and fallback body drawing above it, so missing/replaced cutouts do not change collision, scoring, movement, AI, timing, or character stats.

## 2026-07-14 Font And 2026-07-18 Animation Note

The licensed Chinese UI-font pass is complete. Official `NotoSansSC-Regular.otf` and the SIL Open Font License 1.1 text are stored under `Assets/Resources/FireChampion/Fonts`; `FireChampionFontAssets` loads the font and warms the project-authored runtime glyph set before the first UI draw. Unity validation, 1.5-second Player captures, visible 30-second performance QA, and 60-second stability QA passed after integration.

The animation audit found that the original role PNGs were unsliced whole textures with baked visual layers, while `FireChampionCharacterMotion` only transformed the complete image. Asset Brief C was updated to a fixed 4x4 sheet contract with explicit foot/socket anchors and a clean-master approval stage. On 2026-07-18, all four masters and normalized sheets were approved and integrated through `FireChampionCharacterAnimationAssets` and `FireChampionCharacterAnimator`; static cutouts and procedural bodies remain ordered fallbacks.

## Current Verification Status

This document started as source-only planning work. As of 2026-07-18, Asset Brief A has an integrated PNG pass, Asset Brief B has an integrated court-background pass, Asset Brief C has four approved masters plus four integrated 4x4 animation sheets, Asset Brief D has an integrated generated WAV pass, and the licensed Chinese UI-font pass is integrated. Unity validation, Windows build, visible role/state captures, performance QA, stability QA, local-PVP flow QA, and direct-IP loopback passed for the animation integration. Higher-fidelity courts, extra VFX frames, additional reaction/attack clips, and polish-grade audio remain optional future work.
