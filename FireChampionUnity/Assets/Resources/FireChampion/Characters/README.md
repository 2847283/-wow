# Fire Champion Character Cutouts

This folder contains project-owned transparent 512x512 PNG character cutouts used by `FireChampionCharacterAssets`.

Runtime load paths:

- `Resources.Load<Texture2D>("FireChampion/Characters/character_core_cutout")`
- `Resources.Load<Texture2D>("FireChampion/Characters/character_dash_cutout")`
- `Resources.Load<Texture2D>("FireChampion/Characters/character_heavy_cutout")`
- `Resources.Load<Texture2D>("FireChampion/Characters/character_trick_cutout")`

These files are deterministic prototype drawings generated for this project on 2026-06-28. They are not downloaded from the web and are not copied from third-party art.

The match renderer draws these as a visual body layer under the existing dynamic racket, limb, swing, and skill feedback. Missing textures fall back to the existing procedural player drawing and do not affect hit boxes, movement, scoring, AI, or character stats.
