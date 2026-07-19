# Fire Champion Character Master Asset Prompts - 2026-07-18

## Approved Asset Brief

- Category: 2D playable-character animation assets.
- Subtype: Four clean master poses followed by four side-view gameplay animation sheets.
- Game context: Fast side-view 1v1 arcade badminton.
- Use in game: Replace the current static one-piece cutouts without changing collision, movement, racket hit position, scoring, AI, or balance.
- Camera/view: Full-body strict side view, facing right; runtime mirroring supplies the opposite direction.
- Style: Polished modern arcade-sports cartoon, solid limbs, stable dark outlines, flat color with restrained cel shading, clear silhouette at gameplay size.
- Master canvas: 512x512 transparent PNG per role.
- Animation canvas after master approval: 1024x1024 transparent PNG per role, fixed 4x4 grid, 256x256 cells, foot anchor `(128,232)`.
- Master background workflow: perfectly flat `#00FF00` chroma-key source, then local alpha removal and 512x512 validation.
- Equipment: No racket in the character master. Unity renders the racket separately so the visual contact point can match `RacketPosition`.
- Avoid: text, logos, sponsor marks, watermarks, extra characters, extra limbs, cropped feet, baked racket, baked role icon, baked shadow, speed lines, skill VFX, inconsistent proportions, photorealism, complex background.

## Shared Master Prompt Contract

Use case: stylized-concept.

Asset type: master reference for a game-ready side-view playable badminton character.

Create exactly one adult human athlete. Use the supplied current role cutout only as a palette and role-silhouette reference; replace its prototype stick-like construction with a polished solid-limbed 2D cartoon athlete. Strict full-body side view facing right, centered on one consistent ground baseline, with generous padding around the head, hair, hands, legs, and shoes. Use stable dark outlines, clean flat shapes, restrained cel shading, and readable modern arcade-sports proportions. The pose is a neutral badminton-ready idle stance that can become the identity source for later animation frames. Both feet and both arms must be anatomically coherent and readable.

No racket, shuttlecock, role icon, ground shadow, glow, speed line, trail, skill effect, text, logo, watermark, scenery, floor plane, or extra character. No cropped body parts, extra fingers or limbs, transparent clothing, photorealism, 3D render, front view, three-quarter view, or inconsistent anatomy.

Create the subject on a perfectly flat solid `#00FF00` chroma-key background for background removal. The background must be one uniform color with no shadows, gradients, texture, reflections, floor plane, or lighting variation. Do not use `#00FF00` anywhere in the subject. Keep crisp opaque edges and generous separation from the background.

## Final Image Prompt - CORE Master

Apply the Shared Master Prompt Contract.

Subject: CORE, an adult male balanced all-round badminton athlete with a medium athletic build and symmetrical proportions. Short black hair, clean side-profile face, gray-blue eyes, calm focused expression. He reads as controlled, reliable, and technically precise rather than aggressive.

Outfit: clean white and silver competitive badminton shirt and shorts, pale blue-gray side panels, dark neutral compression layer and shoe soles, simple white court shoes. Symmetrical practical sportswear with no sponsor marks and no loose accessories.

Pose and silhouette: upright balanced ready stance, even weight distribution, relaxed shoulders, hands prepared for a separately rendered racket. Preserve the existing CORE white/silver identity while raising the finish to production-quality 2D character art.

## Final Image Prompt - DASH Master

Apply the Shared Master Prompt Contract.

Subject: DASH, an adult female speed-specialist badminton athlete with a slim athletic build, long agile legs, and a compact forward-leaning silhouette. Cyan-black high ponytail, sharp clean side-profile face, deep blue eyes, openly competitive energetic expression. She reads as cheerful, fast, and eager to attack space.

Outfit: lightweight cyan and deep-blue competitive badminton top and shorts, black flexible compression accents, cyan court shoes, streamlined seams that support a speed identity. No sponsor marks, jewelry, loose ribbons, or equipment.

Pose and silhouette: low forward-ready stance with one foot slightly ahead and the center of mass prepared to burst forward. Keep the ponytail as one clean opaque shape suitable for later animation and chroma-key removal.

## Final Image Prompt - HEAVY Master

Apply the Shared Master Prompt Contract.

Subject: HEAVY, an adult male power-specialist badminton athlete with a broad muscular build, thick shoulders, strong legs, and a planted silhouette. Short dark-brown hair, wide jaw, amber eyes, composed but intimidating expression. He reads as a forceful court enforcer who pressures opponents through raw impact.

Outfit: sturdy orange and deep-red competitive badminton shirt and shorts with dark graphite reinforcement panels, substantial court shoes, simple durable athletic materials. No armor, sponsor marks, loose accessories, or equipment.

Pose and silhouette: wide stable ready stance, lowered center of gravity, squared shoulders, hands prepared for a separately rendered racket. Powerful but still recognizably a badminton player, not a bodybuilder or fantasy warrior.

## Final Image Prompt - TRICK Master

Apply the Shared Master Prompt Contract.

Subject: TRICK, an adult female deception-specialist badminton athlete with a lean flexible build, long fluid limbs, and an angled unpredictable silhouette. Purple-black asymmetrical short hair rendered as a clean opaque shape, sharp side-profile face, teal-green eyes, playful provocative expression. She reads as a flamboyant confident show player who disguises intent.

Outfit: lightweight violet and lavender competitive badminton top and shorts, dark plum flexible panels, violet court shoes, subtle angled seam language without dangling fabric. No sponsor marks, jewelry, loose ribbons, or equipment.

Pose and silhouette: relaxed off-center ready stance with controlled wrist and shoulder asymmetry, suggesting misdirection without breaking anatomical clarity. Keep the design mirror-safe enough for runtime horizontal flipping.

## Approved Derived Animation Prompt Contract

The user approved all four masters on 2026-07-18. Use the matching approved transparent master as the sole identity reference for each role.

Create exactly one 1024x1024 game-ready animation spritesheet arranged as a strict 4-column by 4-row grid. Every cell is exactly 256x256 pixels with no gutters, labels, borders, dividers, or grid lines. Within every cell, show exactly one complete adult athlete in full-body side view facing right. Keep the same face, hairstyle, body proportions, outfit shapes, palette, dark outline weight, flat-color treatment, and restrained cel shading as the approved master. Place the ground-contact foot anchor at top-origin cell coordinate `(128,232)` in every frame. Preserve consistent character scale and leave all anatomy inside the cell.

Use a perfectly flat solid `#00FF00` chroma-key background across the entire sheet, with no gradients, lighting changes, texture, shadows, floor plane, or gaps. Do not use `#00FF00` on the athlete. After generation, remove the chroma background locally and deliver a 1024x1024 8-bit RGBA PNG with fully transparent outer borders and corners.

Animation layout, read left to right:

- Row 0, idle loop: neutral ready pose; slight compression/breath in; slight rise/breath out; return toward neutral.
- Row 1, court footwork loop: push-off; compact side stride; passing/weight-transfer pose; planted recovery. The loop must read as badminton court movement rather than running.
- Row 2, airborne sequence: takeoff compression; rising pose; compact apex pose; controlled falling/landing-ready pose.
- Row 3, swing sequence for a separately rendered racket: ready/wind-up; decisive contact pose; follow-through; balanced recovery.

No racket, shuttlecock, role icon, ground shadow, glow, speed line, trail, impact burst, skill effect, text, logo, watermark, scenery, floor plane, extra character, extra limb, cropped foot, photorealism, 3D render, front view, or three-quarter view. Do not change identity or redesign the costume between frames. Hands must remain anatomically coherent and shaped to plausibly hold the separately rendered runtime racket.

## Role Animation Deltas

- CORE: balanced, economical technique; minimal torso sway; symmetrical recovery; calm precision.
- DASH: quick low footwork, compact explosive takeoff, energetic forward drive, high-ponytail motion that remains one clean opaque shape.
- HEAVY: planted weight shifts, forceful takeoff, strong shoulder rotation, heavy but controlled follow-through; preserve the broad silhouette without bodybuilder exaggeration.
- TRICK: fluid off-center rhythm, deceptive wrist and shoulder timing, graceful airborne pose, playful late-contact body language; preserve readable anatomy and mirror-safe silhouette.
